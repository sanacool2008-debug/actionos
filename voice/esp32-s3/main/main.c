#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "esp_event.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "wake.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/task.h"
#include "led_strip.h"
#include "mbedtls/base64.h"
#include "nvs.h"
#include "nvs_flash.h"

static const char *TAG = "edge_fsc_s3";

#define SAMPLE_RATE_HZ     16000
#define BITS_PER_SAMPLE    16
#define CHANNELS           1
#define MAX_PCM_BYTES      (SAMPLE_RATE_HZ * (BITS_PER_SAMPLE / 8) * CHANNELS * CONFIG_EDGE_FSC_MAX_RECORD_SEC)
#define WAV_HEADER_SIZE    44
#define TOKEN_MAX_LEN      192

#define WIFI_CONNECTED_BIT BIT0
#define WIFI_FAIL_BIT      BIT1

static EventGroupHandle_t s_wifi_events;
static int s_wifi_retries = 0;
static bool s_wifi_ok = false;
static char s_token[TOKEN_MAX_LEN];
static i2s_chan_handle_t s_tx_chan = NULL;
static i2s_chan_handle_t s_rx_chan = NULL;

typedef struct {
    char *buf;
    size_t len;
    size_t cap;
} http_buf_t;

static esp_err_t http_event_handler(esp_http_client_event_t *evt) {
    http_buf_t *resp = (http_buf_t *)evt->user_data;
    if (!resp) return ESP_OK;
    if (evt->event_id == HTTP_EVENT_ON_DATA && evt->data && evt->data_len > 0) {
        size_t needed = resp->len + (size_t)evt->data_len + 1;
        if (needed > resp->cap) {
            size_t new_cap = needed * 2;
            char *next = heap_caps_realloc(resp->buf, new_cap, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
            if (!next) return ESP_ERR_NO_MEM;
            resp->buf = next;
            resp->cap = new_cap;
        }
        memcpy(resp->buf + resp->len, evt->data, (size_t)evt->data_len);
        resp->len += (size_t)evt->data_len;
        resp->buf[resp->len] = '\0';
    }
    return ESP_OK;
}

static void wifi_event_handler(void *arg, esp_event_base_t base, int32_t id, void *data) {
    (void)arg;
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        if (s_wifi_retries < 10) {
            s_wifi_retries++;
            esp_wifi_connect();
        } else {
            xEventGroupSetBits(s_wifi_events, WIFI_FAIL_BIT);
        }
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *ev = (ip_event_got_ip_t *)data;
        ESP_LOGI(TAG, "Got IP: " IPSTR, IP2STR(&ev->ip_info.ip));
        s_wifi_retries = 0;
        xEventGroupSetBits(s_wifi_events, WIFI_CONNECTED_BIT);
    }
}

static esp_err_t wifi_init_sta(void) {
    if (strlen(CONFIG_EDGE_FSC_WIFI_SSID) == 0) {
        ESP_LOGW(TAG, "CONFIG_EDGE_FSC_WIFI_SSID is empty; skipping Wi-Fi connect");
        return ESP_ERR_INVALID_ARG;
    }
    s_wifi_events = xEventGroupCreate();
    esp_netif_create_default_wifi_sta();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, &wifi_event_handler, NULL, NULL));

    wifi_config_t wcfg = {0};
    strncpy((char *)wcfg.sta.ssid, CONFIG_EDGE_FSC_WIFI_SSID, sizeof(wcfg.sta.ssid) - 1);
    strncpy((char *)wcfg.sta.password, CONFIG_EDGE_FSC_WIFI_PASSWORD, sizeof(wcfg.sta.password) - 1);
    wcfg.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wcfg));
    ESP_ERROR_CHECK(esp_wifi_start());

    EventBits_t bits = xEventGroupWaitBits(
        s_wifi_events, WIFI_CONNECTED_BIT | WIFI_FAIL_BIT, pdFALSE, pdFALSE, pdMS_TO_TICKS(30000));
    return (bits & WIFI_CONNECTED_BIT) ? ESP_OK : ESP_FAIL;
}

static void load_token_from_nvs(void) {
    nvs_handle_t h;
    if (nvs_open(CONFIG_EDGE_FSC_TOKEN_NVS_NAMESPACE, NVS_READONLY, &h) != ESP_OK) {
        ESP_LOGW(TAG, "No runtime bearer_token in NVS namespace '%s'", CONFIG_EDGE_FSC_TOKEN_NVS_NAMESPACE);
        return;
    }
    size_t len = sizeof(s_token);
    if (nvs_get_str(h, "bearer_token", s_token, &len) != ESP_OK) {
        s_token[0] = '\0';
    }
    nvs_close(h);
}

#define I2C_SDA_GPIO       5
#define I2C_SCL_GPIO       6
#define AIC3204_I2C_ADDR   0x18
#define RGB_LED_GPIO       1

static led_strip_handle_t s_led = NULL;

static void rgb_led_init(void) {
    led_strip_config_t strip_cfg = {
        .strip_gpio_num = RGB_LED_GPIO,
        .max_leds = 1,
        .led_model = LED_MODEL_WS2812,
        .color_component_format = LED_STRIP_COLOR_COMPONENT_FMT_GRB,
    };
    led_strip_rmt_config_t rmt_cfg = {
        .clk_src = RMT_CLK_SRC_DEFAULT,
        .resolution_hz = 10 * 1000 * 1000,
        .flags.with_dma = false,
    };
    if (led_strip_new_rmt_device(&strip_cfg, &rmt_cfg, &s_led) != ESP_OK) {
        ESP_LOGW(TAG, "WS2812 LED init failed on GPIO%d", RGB_LED_GPIO);
        s_led = NULL;
        return;
    }
    ESP_LOGI(TAG, "WS2812 RGB LED ready on GPIO%d", RGB_LED_GPIO);
}

static void rgb_set(uint8_t r, uint8_t g, uint8_t b) {
    if (!s_led) return;
    led_strip_set_pixel(s_led, 0, r, g, b);
    led_strip_refresh(s_led);
}

static void rgb_blink_wake(void) {
    rgb_set(0, 120, 255);
    vTaskDelay(pdMS_TO_TICKS(80));
    rgb_set(0, 0, 0);
    vTaskDelay(pdMS_TO_TICKS(60));
    rgb_set(0, 120, 255); /* stay bright blue while listening */
}

static void drain_i2s_rx(uint32_t ms) {
    int32_t dump[256];
    size_t br = 0;
    TickType_t end = xTaskGetTickCount() + pdMS_TO_TICKS(ms);
    while (xTaskGetTickCount() < end) {
        i2s_channel_read(s_rx_chan, dump, sizeof(dump), &br, pdMS_TO_TICKS(50));
    }
}

static i2c_master_dev_handle_t s_aic3204 = NULL;

static esp_err_t aic3204_write_reg(i2c_master_dev_handle_t dev, uint8_t page, uint8_t reg, uint8_t val) {
    uint8_t page_cmd[2] = {0x00, page};
    uint8_t data_cmd[2] = {reg, val};
    esp_err_t err = i2c_master_transmit(dev, page_cmd, sizeof(page_cmd), 100);
    if (err != ESP_OK) return err;
    return i2c_master_transmit(dev, data_cmd, sizeof(data_cmd), 100);
}

static void aic3204_set_speaker_muted(bool muted) {
    if (!s_aic3204) return;
    if (muted) {
        /* Mute analog drivers (HPL/HPR/LOL/LOR) and DAC digital volume to silence idle hum */
        aic3204_write_reg(s_aic3204, 1, 0x10, 0x40);
        aic3204_write_reg(s_aic3204, 1, 0x11, 0x40);
        aic3204_write_reg(s_aic3204, 1, 0x12, 0x40);
        aic3204_write_reg(s_aic3204, 1, 0x13, 0x40);
        aic3204_write_reg(s_aic3204, 0, 64, 0x0C);
    } else {
        /* Unmute at clean 0 dB for playback (lower hiss than +6 dB) */
        aic3204_write_reg(s_aic3204, 0, 64, 0x00);
        aic3204_write_reg(s_aic3204, 0, 65, 0x00);
        aic3204_write_reg(s_aic3204, 1, 0x10, 0x00);
        aic3204_write_reg(s_aic3204, 1, 0x11, 0x00);
        aic3204_write_reg(s_aic3204, 1, 0x12, 0x00);
        aic3204_write_reg(s_aic3204, 1, 0x13, 0x00);
    }
}

static void aic3204_init_speaker(void) {
    i2c_master_bus_config_t bus_cfg = {
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .i2c_port = I2C_NUM_0,
        .scl_io_num = I2C_SCL_GPIO,
        .sda_io_num = I2C_SDA_GPIO,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t err = i2c_new_master_bus(&bus_cfg, &bus);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "I2C bus init failed (%s); skipping AIC3204 init", esp_err_to_name(err));
        return;
    }
    i2c_device_config_t dev_cfg = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = AIC3204_I2C_ADDR,
        .scl_speed_hz = 100000,
    };
    i2c_master_dev_handle_t dev = NULL;
    err = i2c_master_bus_add_device(bus, &dev_cfg, &dev);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "AIC3204 add device failed (%s)", esp_err_to_name(err));
        return;
    }
    /* Non-fatal probe & start muted for ReSpeaker Lite JST speaker (LOL/LOR) */
    err = aic3204_write_reg(dev, 1, 0x0E, 0x08); /* Route Left DAC to LOL */
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "AIC3204 at 0x%02X not responding (%s); XMOS may own codec", AIC3204_I2C_ADDR, esp_err_to_name(err));
        return;
    }
    aic3204_write_reg(dev, 1, 0x0F, 0x08); /* Route Right DAC to LOR */
    s_aic3204 = dev;
    aic3204_set_speaker_muted(true);
    ESP_LOGI(TAG, "AIC3204 ready with auto-mute (idle=muted, playback=0dB) over I2C (SDA=%d SCL=%d)",
             I2C_SDA_GPIO, I2C_SCL_GPIO);
}

static void init_usr_button(void) {
    gpio_config_t btn = {
        .pin_bit_mask = 1ULL << CONFIG_EDGE_FSC_PTT_BUTTON_GPIO,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&btn);
    ESP_LOGI(TAG, "USR button ready on GPIO%d (active-low)", CONFIG_EDGE_FSC_PTT_BUTTON_GPIO);
}

static esp_err_t i2s_init_respeaker(void) {
    /* Official respeaker/ReSpeaker_Lite default: XMOS XU316 is I2S MASTER, ESP32-S3 is SLAVE */
    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_SLAVE);
    ESP_ERROR_CHECK(i2s_new_channel(&chan_cfg, &s_tx_chan, &s_rx_chan));

    i2s_std_config_t std_cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(SAMPLE_RATE_HZ),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = CONFIG_EDGE_FSC_I2S_MCLK_GPIO,
            .bclk = CONFIG_EDGE_FSC_I2S_BCLK_GPIO,
            .ws = CONFIG_EDGE_FSC_I2S_WS_GPIO,
            .dout = CONFIG_EDGE_FSC_I2S_DOUT_GPIO,
            .din = CONFIG_EDGE_FSC_I2S_DIN_GPIO,
            .invert_flags = { .mclk_inv = false, .bclk_inv = false, .ws_inv = false },
        },
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(s_tx_chan, &std_cfg));
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(s_rx_chan, &std_cfg));
    ESP_ERROR_CHECK(i2s_channel_enable(s_tx_chan));
    ESP_ERROR_CHECK(i2s_channel_enable(s_rx_chan));
    ESP_LOGI(TAG, "I2S ready (MCLK=%d BCLK=%d WS=%d DOUT=%d DIN=%d, %dHz, 32-bit stereo SLAVE)",
             CONFIG_EDGE_FSC_I2S_MCLK_GPIO, CONFIG_EDGE_FSC_I2S_BCLK_GPIO, CONFIG_EDGE_FSC_I2S_WS_GPIO,
             CONFIG_EDGE_FSC_I2S_DOUT_GPIO, CONFIG_EDGE_FSC_I2S_DIN_GPIO, SAMPLE_RATE_HZ);
    return ESP_OK;
}

static void write_wav_header(uint8_t *hdr, uint32_t pcm_bytes) {
    uint32_t chunk_size = 36 + pcm_bytes;
    uint32_t sample_rate = SAMPLE_RATE_HZ;
    uint16_t channels = CHANNELS;
    uint16_t bps = BITS_PER_SAMPLE;
    uint32_t byte_rate = sample_rate * channels * (bps / 8);
    uint16_t block_align = channels * (bps / 8);

    memcpy(hdr + 0, "RIFF", 4);
    memcpy(hdr + 4, &chunk_size, 4);
    memcpy(hdr + 8, "WAVEfmt ", 8);
    uint32_t subchunk1 = 16;
    uint16_t audio_fmt = 1;
    memcpy(hdr + 16, &subchunk1, 4);
    memcpy(hdr + 20, &audio_fmt, 2);
    memcpy(hdr + 22, &channels, 2);
    memcpy(hdr + 24, &sample_rate, 4);
    memcpy(hdr + 28, &byte_rate, 4);
    memcpy(hdr + 32, &block_align, 2);
    memcpy(hdr + 34, &bps, 2);
    memcpy(hdr + 36, "data", 4);
    memcpy(hdr + 40, &pcm_bytes, 4);
}

static void play_wav_bytes(const uint8_t *wav, size_t len) {
    if (!wav || len <= WAV_HEADER_SIZE) return;
    aic3204_set_speaker_muted(false);
    vTaskDelay(pdMS_TO_TICKS(20));
    size_t offset = WAV_HEADER_SIZE;
    int32_t stereo_chunk[512];
    while (offset + 2 <= len) {
        size_t mono_samples = (len - offset) / 2;
        if (mono_samples > 256) mono_samples = 256;
        const int16_t *src = (const int16_t *)(wav + offset);
        for (size_t i = 0; i < mono_samples; i++) {
            int32_t s32 = ((int32_t)src[i]) << 16;
            stereo_chunk[i * 2] = s32;
            stereo_chunk[i * 2 + 1] = s32;
        }
        size_t written = 0;
        if (i2s_channel_write(s_tx_chan, stereo_chunk, mono_samples * 8, &written, pdMS_TO_TICKS(500)) != ESP_OK) break;
        offset += mono_samples * 2;
    }
    vTaskDelay(pdMS_TO_TICKS(30));
    aic3204_set_speaker_muted(true);
}

static void send_wav_to_backend(const uint8_t *wav, size_t wav_len) {
    size_t b64_cap = ((wav_len + 2) / 3) * 4 + 1;
    unsigned char *b64 = heap_caps_malloc(b64_cap, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!b64) {
        ESP_LOGE(TAG, "PSRAM alloc failed for base64 (%u bytes)", (unsigned)b64_cap);
        return;
    }
    size_t b64_len = 0;
    if (mbedtls_base64_encode(b64, b64_cap, &b64_len, wav, wav_len) != 0) {
        free(b64);
        ESP_LOGE(TAG, "Base64 encode failed");
        return;
    }
    b64[b64_len] = '\0';

    /* Build JSON directly in PSRAM to avoid large internal SRAM allocations/fragmentation */
    const char *prefix = "{\"file_name\":\"utterance.wav\",\"confirmed\":false,\"audio_base64\":\"";
    const char *suffix = "\"}";
    size_t body_len = strlen(prefix) + b64_len + strlen(suffix);
    char *body = heap_caps_malloc(body_len + 1, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!body) {
        free(b64);
        ESP_LOGE(TAG, "PSRAM alloc failed for JSON body (%u bytes)", (unsigned)(body_len + 1));
        return;
    }
    size_t p_len = strlen(prefix);
    memcpy(body, prefix, p_len);
    memcpy(body + p_len, b64, b64_len);
    memcpy(body + p_len + b64_len, suffix, strlen(suffix) + 1);
    free(b64);

    ESP_LOGI(TAG, "Heap before HTTP: int=%u psram=%u body=%u",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
             (unsigned)body_len);

    char url[256];
    snprintf(url, sizeof(url), "%s/voice/audio", CONFIG_EDGE_FSC_BACKEND_BASE_URL);
    http_buf_t resp = {
        .buf = heap_caps_calloc(1, 512, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT),
        .len = 0,
        .cap = 512,
    };
    if (!resp.buf) {
        free(body);
        ESP_LOGE(TAG, "PSRAM alloc failed for HTTP response buffer");
        return;
    }
    esp_http_client_config_t cfg = {
        .url = url,
        .method = HTTP_METHOD_POST,
        .timeout_ms = 20000,
        .event_handler = http_event_handler,
        .user_data = &resp,
    };
    esp_http_client_handle_t client = esp_http_client_init(&cfg);
    if (!client) {
        free(body);
        free(resp.buf);
        ESP_LOGE(TAG, "HTTP client init failed (invalid backend URL?)");
        return;
    }
    esp_http_client_set_header(client, "Content-Type", "application/json");
    if (s_token[0] != '\0') {
        char auth[TOKEN_MAX_LEN + 16];
        snprintf(auth, sizeof(auth), "Bearer %s", s_token);
        esp_http_client_set_header(client, "Authorization", auth);
    }
    esp_http_client_set_post_field(client, body, (int)strlen(body));
    esp_err_t err = esp_http_client_perform(client);
    int code = esp_http_client_get_status_code(client);
    esp_http_client_cleanup(client);
    free(body);

    if (err == ESP_OK && code == 200 && resp.buf) {
        cJSON *parsed = cJSON_Parse(resp.buf);
        if (parsed) {
            const cJSON *intent = cJSON_GetObjectItem(parsed, "intent");
            const cJSON *spoken = cJSON_GetObjectItem(parsed, "spoken_response");
            const cJSON *tts_b64 = cJSON_GetObjectItem(parsed, "audio_base64");
            ESP_LOGI(TAG, "Voice response intent=%s spoken=%s",
                     cJSON_IsString(intent) ? intent->valuestring : "?",
                     cJSON_IsString(spoken) ? spoken->valuestring : "?");
            if (cJSON_IsString(tts_b64) && tts_b64->valuestring && strlen(tts_b64->valuestring) > 0) {
                size_t slen = strlen(tts_b64->valuestring);
                size_t out_cap = (slen * 3) / 4 + 4;
                uint8_t *tts_wav = heap_caps_malloc(out_cap, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
                size_t out_len = 0;
                if (tts_wav && mbedtls_base64_decode(tts_wav, out_cap, &out_len,
                                                     (const unsigned char *)tts_b64->valuestring, slen) == 0) {
                    rgb_set(0, 180, 120); /* cyan while speaking */
                    play_wav_bytes(tts_wav, out_len);
                }
                free(tts_wav);
            }
            cJSON_Delete(parsed);
        }
    } else {
        ESP_LOGW(TAG, "POST /voice/audio failed: err=%s HTTP %d", esp_err_to_name(err), code);
    }
    free(resp.buf);
    ESP_LOGI(TAG, "Heap after HTTP:  int=%u psram=%u",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
}

static int64_t calc_rms(const int16_t *samples, size_t count) {
    if (count == 0) return 0;
    int64_t sum = 0;
    for (size_t i = 0; i < count; i++) {
        int64_t v = samples[i];
        sum += v * v;
    }
    int64_t mean = sum / (int64_t)count;
    /* Simple integer sqrt */
    int64_t x = mean;
    int64_t r = 0;
    if (x > 0) {
        int64_t bit = 1LL << 30;
        while (bit > x) bit >>= 2;
        while (bit != 0) {
            if (x >= r + bit) {
                x -= r + bit;
                r = (r >> 1) + bit;
            } else {
                r >>= 1;
            }
            bit >>= 2;
        }
    }
    return r;
}

/* Offline USR-button mode: capture 10 s of raw right-channel mic audio and
 * stream it as base64 over serial for Edge Impulse training data. */
static void training_capture(void) {
    const size_t total_samples = (size_t)SAMPLE_RATE_HZ * 10;
    int16_t *pcm = heap_caps_malloc(total_samples * sizeof(int16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!pcm) {
        ESP_LOGE(TAG, "PSRAM alloc failed for training capture");
        return;
    }
    rgb_set(255, 0, 0); /* red = recording */
    drain_i2s_rx(200);
    size_t got = 0;
    while (got < total_samples) {
        int32_t stereo[512];
        size_t br = 0;
        if (i2s_channel_read(s_rx_chan, stereo, sizeof(stereo), &br, pdMS_TO_TICKS(200)) == ESP_OK && br >= 8) {
            size_t frames = br / 8;
            if (got + frames > total_samples) frames = total_samples - got;
            for (size_t i = 0; i < frames; i++) {
                pcm[got + i] = (int16_t)(stereo[i * 2 + 1] >> 16); /* Right = wake channel */
            }
            got += frames;
        }
    }
    rgb_set(120, 0, 120); /* purple = streaming */
    static const char b64[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const uint8_t *raw = (const uint8_t *)pcm;
    size_t total = total_samples * sizeof(int16_t);
    printf("TRAINING_BEGIN %u\n", (unsigned)total);
    char line[97];
    for (size_t i = 0; i < total; i += 54) {
        size_t n = total - i < 54 ? total - i : 54;
        size_t o = 0;
        for (size_t j = 0; j < n; j += 3) {
            uint32_t v = (uint32_t)raw[i + j] << 16;
            if (j + 1 < n) v |= (uint32_t)raw[i + j + 1] << 8;
            if (j + 2 < n) v |= (uint32_t)raw[i + j + 2];
            line[o++] = b64[(v >> 18) & 63];
            line[o++] = b64[(v >> 12) & 63];
            line[o++] = (j + 1 < n) ? b64[(v >> 6) & 63] : '=';
            line[o++] = (j + 2 < n) ? b64[v & 63] : '=';
        }
        line[o] = '\0';
        printf("TD:%s\n", line);
    }
    printf("TRAINING_END\n");
    fflush(stdout);
    free(pcm);
    rgb_set(0, 20, 0); /* green = idle */
}

static void record_command_and_send(void) {
    if (!s_wifi_ok) {
        ESP_LOGW(TAG, "Offline: skipping command recording and upload");
        rgb_set(0, 120, 255); /* hold blue so the wake is visibly confirmed */
        vTaskDelay(pdMS_TO_TICKS(800));
        rgb_set(0, 20, 0);
        return;
    }
    uint8_t *wav = heap_caps_malloc(WAV_HEADER_SIZE + MAX_PCM_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!wav) {
        ESP_LOGE(TAG, "Failed to allocate WAV buffer in PSRAM");
        return;
    }

    ESP_LOGI(TAG, "Wake word heard! Listening for command...");
    size_t pcm_len = 0;
    int silent_chunks = 0;
    bool speech_started = false;
    const int64_t rms_threshold = 450;
    const int max_silent_chunks = 38; /* ~1.2s at 1024-byte (32ms) chunks */

    while (pcm_len < MAX_PCM_BYTES) {
        size_t bytes_read = 0;
        int32_t stereo_buf[512]; /* 256 stereo 32-bit frames = 256 mono 16-bit samples */
        size_t want_stereo = sizeof(stereo_buf);
        if (i2s_channel_read(s_rx_chan, stereo_buf, want_stereo, &bytes_read, pdMS_TO_TICKS(200)) == ESP_OK && bytes_read >= 8) {
            size_t frames = bytes_read / 8;
            int16_t *dst = (int16_t *)(wav + WAV_HEADER_SIZE + pcm_len);
            if (pcm_len + frames * 2 > MAX_PCM_BYTES) frames = (MAX_PCM_BYTES - pcm_len) / 2;
            for (size_t i = 0; i < frames; i++) {
                /* ReSpeaker Lite v1.1.0: channel_0 (Left) is tuned for ASR / Whisper */
                dst[i] = (int16_t)(stereo_buf[i * 2] >> 16);
            }
            int64_t rms = calc_rms(dst, frames);
            pcm_len += frames * 2;
            if (rms >= rms_threshold) {
                speech_started = true;
                silent_chunks = 0;
            } else if (speech_started) {
                silent_chunks++;
                if (silent_chunks >= max_silent_chunks) {
                    break;
                }
            }
        }
    }

    if (pcm_len > SAMPLE_RATE_HZ / 2) {
        write_wav_header(wav, (uint32_t)pcm_len);
        ESP_LOGI(TAG, "Captured %u bytes PCM command; uploading...", (unsigned)pcm_len);
        rgb_set(160, 0, 180); /* purple while Groq thinks */
        send_wav_to_backend(wav, WAV_HEADER_SIZE + pcm_len);
    } else {
        ESP_LOGW(TAG, "Command too short (%u bytes); ignoring", (unsigned)pcm_len);
    }
    free(wav);
    /* Drain stale DMA / speaker echo so Sarvam does not immediately re-trigger */
    drain_i2s_rx(500);
    rgb_set(0, 20, 0); /* dim green = idle listening */
}

void app_main(void) {
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    load_token_from_nvs();
    rgb_led_init();
    rgb_set(120, 100, 0); /* dim yellow = booting */
    init_usr_button();
    {
        /* Console RX: 'R' over USB starts a training capture (button is
         * unreliable on this board). */
        usb_serial_jtag_driver_config_t jtag_cfg = {
            .rx_buffer_size = 256,
            .tx_buffer_size = 0,
        };
        ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&jtag_cfg));
    }
    ESP_ERROR_CHECK(i2s_init_respeaker());
    aic3204_init_speaker();

    s_wifi_ok = (wifi_init_sta() == ESP_OK);
    if (!s_wifi_ok) {
        ESP_LOGW(TAG, "Wi-Fi not connected; wake-word uploads paused until configured");
    }

    wake_reset();
    const int audio_chunksize = WAKE_CHUNK;
    int32_t *stereo_in = heap_caps_malloc((size_t)audio_chunksize * 2 * sizeof(int32_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    int16_t *audio_buf = heap_caps_malloc((size_t)audio_chunksize * sizeof(int16_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    int16_t *l_buf = heap_caps_malloc((size_t)audio_chunksize * sizeof(int16_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    int16_t *r_buf = heap_caps_malloc((size_t)audio_chunksize * sizeof(int16_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!stereo_in || !audio_buf || !l_buf || !r_buf) {
        ESP_LOGE(TAG, "Failed to allocate Sarvam audio buffers (%d samples)", audio_chunksize);
        return;
    }

    ESP_LOGI(TAG, "Sarvam ready, or press USR (GPIO%d)", CONFIG_EDGE_FSC_PTT_BUTTON_GPIO);
    rgb_set(0, 20, 0);
    uint32_t loop_cnt = 0;
    int64_t max_l = 0, max_r = 0;
    int32_t max_abs = 0;
    TickType_t cooldown_until = xTaskGetTickCount();
    while (true) {
        uint8_t rx = 0;
        while (usb_serial_jtag_read_bytes(&rx, 1, 0) > 0) {
            if (rx == 'R' && !s_wifi_ok) {
                ESP_LOGI(TAG, "Console 'R' received; recording 10s training sample...");
                training_capture();
                wake_reset();
                cooldown_until = xTaskGetTickCount() + pdMS_TO_TICKS(1200);
            }
        }
        if (gpio_get_level(CONFIG_EDGE_FSC_PTT_BUTTON_GPIO) == 0) {
            if (s_wifi_ok) {
                ESP_LOGI(TAG, "USR button pressed! Listening for command...");
                rgb_blink_wake();
                record_command_and_send();
            } else {
                ESP_LOGI(TAG, "USR button pressed! Recording 10s training sample...");
                training_capture();
            }
            wake_reset();
            cooldown_until = xTaskGetTickCount() + pdMS_TO_TICKS(1200);
            while (gpio_get_level(CONFIG_EDGE_FSC_PTT_BUTTON_GPIO) == 0) {
                vTaskDelay(pdMS_TO_TICKS(50));
            }
            continue;
        }
        size_t bytes_read = 0;
        size_t want_bytes = (size_t)audio_chunksize * 2 * sizeof(int32_t);
        if (i2s_channel_read(s_rx_chan, stereo_in, want_bytes, &bytes_read, pdMS_TO_TICKS(500)) == ESP_OK && bytes_read == want_bytes) {
            for (int i = 0; i < audio_chunksize; i++) {
                int16_t l = (int16_t)(stereo_in[i * 2] >> 16);
                int16_t r = (int16_t)(stereo_in[i * 2 + 1] >> 16);
                l_buf[i] = l;
                r_buf[i] = r;
                /* ReSpeaker Lite v1.1.0: channel_1 (Right) is tuned for wake-word detection.
                 * Feed raw level (no boost) so inference matches studio-recorded training data. */
                audio_buf[i] = r;
                int32_t a = r < 0 ? -(int32_t)r : (int32_t)r;
                if (a > max_abs) max_abs = a;
            }
            int64_t rl = calc_rms(l_buf, (size_t)audio_chunksize);
            int64_t rr = calc_rms(r_buf, (size_t)audio_chunksize);
            if (rl > max_l) max_l = rl;
            if (rr > max_r) max_r = rr;
            if (++loop_cnt % 32 == 0) {
                ESP_LOGI(TAG, "Mic: rms_L=%lld rms_R=%lld abs=%ld raw0=0x%08lx",
                         (long long)max_l, (long long)max_r, (long)max_abs,
                         (unsigned long)stereo_in[0]);
                max_l = 0;
                max_r = 0;
                max_abs = 0;
            }
            if (cooldown_until && (int32_t)(xTaskGetTickCount() - cooldown_until) < 0) continue;
            cooldown_until = 0;
            if (wake_detect(audio_buf)) {
                rgb_blink_wake();
                record_command_and_send();
                wake_reset();
                cooldown_until = xTaskGetTickCount() + pdMS_TO_TICKS(1200);
            }
        }
    }
}
