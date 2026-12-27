#include "audio.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "esp_wn_iface.h"
#include "esp_wn_models.h"
#include "model_path.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "led_strip.h"
#include "mbedtls/base64.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CAPTURE_SAMPLES (16000 * 6)
#define PLAYBACK_SAMPLES (16000 * 30)
static led_strip_handle_t led;
static int16_t *clip;
static int32_t stereo[2 * 256];

static void color(int r, int g, int b) {
    if (!led) return;
    led_strip_set_pixel(led, 0, r, g, b);
    led_strip_refresh(led);
}

static bool line(char *s, size_t capacity, int64_t deadline) {
    size_t n = 0;
    while (esp_timer_get_time() < deadline) {
        int c = getchar();
        if (c == EOF) {
            clearerr(stdin);
            vTaskDelay(pdMS_TO_TICKS(2));
        } else if (c == '\r' || c == '\n') {
            if (!n) continue;
            s[n] = 0;
            return true;
        } else if (n + 1 < capacity) s[n++] = (char)c;
        else return false;
    }
    return false;
}

// No audio leaves the S3 unless a host acknowledges the current wake event.
static void handle_wake(unsigned sequence) {
    char input[160], request[40];
    color(0, 65, 210);
    snprintf(request, sizeof(request), "CAPTURE %u", sequence);
    printf("ALEXA %u\n", sequence);
    fflush(stdout);
    if (!line(input, sizeof(input), esp_timer_get_time()+600000) || strcmp(input, request)) return;
    int used = 0, quiet = 0;
    bool speech = false;
    while (used + 256 <= CAPTURE_SAMPLES) {
        if (!audio_read(stereo, 256)) break;
        int64_t energy = 0;
        for (int i = 0; i < 256; ++i) {
            int16_t sample = (int16_t)(stereo[i*2] >> 16);
            clip[used++] = sample;
            energy += (int32_t)sample * sample;
        }
        if (energy >= 256 * 450 * 450) {
            speech = true;
            quiet = 0;
        } else if (speech && ++quiet >= 55 && used >= 16000) break;
    }
    if (!speech || used < 4000) {
        puts("SILENCE");
        return;
    }
    color(80, 35, 0);
    printf("PCM %d\n", used * 2);
    const unsigned char *src = (const unsigned char *)clip;
    for (int offset = 0; offset < used*2; offset += 384) {
        unsigned char encoded[513];
        int len = used*2 - offset;
        size_t size = 0;
        if (mbedtls_base64_encode(encoded, sizeof(encoded), &size, src+offset, len > 384 ? 384 : len)) return;
        puts((const char *)encoded);
    }
    puts("END");
    fflush(stdout);
    int64_t deadline = esp_timer_get_time() + 52000000;
    if (!line(input, sizeof(input), deadline)) return;
    unsigned bytes = 0;
    if (sscanf(input,"PLAY %u",&bytes)!=1 || !bytes || bytes%2 || bytes>PLAYBACK_SAMPLES*2) return;
    deadline = esp_timer_get_time() + 25000000;
    unsigned char *dest = (unsigned char *)clip;
    size_t filled = 0;
    while (filled < bytes) {
        if (!line(input,sizeof(input),deadline)) return;
        size_t n = 0;
        if (mbedtls_base64_decode(dest+filled, bytes-filled, &n,
                (unsigned char *)input, strlen(input)) || !n) return;
        filled += n;
    }
    if (!line(input,sizeof(input),deadline) || strcmp(input,"END")) return;
    color(0, 45, 45);
    puts(audio_play(clip,bytes/2) ? "PLAYED" : "PLAYBACK_DISABLED");
}

void app_main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    audio_start();
    led_strip_config_t strip = {.strip_gpio_num=1, .max_leds=1, .led_model=LED_MODEL_WS2812,
                                .color_component_format=LED_STRIP_COLOR_COMPONENT_FMT_GRB};
    led_strip_rmt_config_t rmt = {.clk_src=RMT_CLK_SRC_DEFAULT, .resolution_hz=10000000};
    ESP_ERROR_CHECK(led_strip_new_rmt_device(&strip,&rmt,&led));
    color(45,25,0);
    srmodel_list_t *models = esp_srmodel_init("model");
    char *name = models ? esp_srmodel_filter(models, ESP_WN_PREFIX, "alexa") : NULL;
    if (!name) { ESP_LOGE("wake","Alexa model missing"); return; }
    const esp_wn_iface_t *wn = esp_wn_handle_from_name(name);
    model_iface_data_t *model = wn ? wn->create(name, DET_MODE_90) : NULL;
    if (!model) { ESP_LOGE("wake","WakeNet init failed"); return; }
    int n = wn->get_samp_chunksize(model);
    int32_t *in = heap_caps_malloc(n*8, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    int16_t *right = heap_caps_malloc(n*2, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    clip = heap_caps_malloc(PLAYBACK_SAMPLES*2, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!in || !right || !clip) { ESP_LOGE("wake","No audio memory"); return; }
    unsigned seq = 0, frames = 0;
    int peak = 0;
    int64_t next = 0;
    ESP_LOGI("wake","ActionOS ready %s, %d samples",name,n);
    color(0,15,0);
    while (true) {
        if (!audio_read(in,n)) {
            ESP_LOGW("wake","I2S read failed");
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        for (int i=0; i<n; ++i) {
            int v = (in[2*i+1] >> 16)*2;
            right[i] = v > 32767 ? 32767 : v < -32768 ? -32768 : v;
            if (abs(v) > peak) peak = abs(v);
        }
        if ((frames += n) >= 48000) {
            printf("READY %s peak=%d wakes=%u\n",name,peak,seq);
            frames = peak = 0;
        }
        if (wn->detect(model,right) > 0 && esp_timer_get_time() >= next) {
            handle_wake(++seq);
            memset(clip,0,PLAYBACK_SAMPLES*2);
            next = esp_timer_get_time() + 1200000;
            color(0,15,0);
        }
    }
}
