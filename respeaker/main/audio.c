#include "audio.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <string.h>

static i2s_chan_handle_t rx, tx;
static i2c_master_dev_handle_t codec;
static bool playback_ready;
static int32_t output[512];

static bool reg(uint8_t page, uint8_t address, uint8_t value) {
    uint8_t select[] = {0, page}, data[] = {address, value};
    return i2c_master_transmit(codec, select, 2, 100) == ESP_OK &&
           i2c_master_transmit(codec, data, 2, 100) == ESP_OK;
}

static bool mute(bool quiet) {
    bool ok = true;
    if (quiet) ok &= reg(0, 64, 0x0c);
    // AIC3204 headphone and line outputs. Mute both paths when idle.
    for (int i = 0x10; i <= 0x13; ++i) ok &= reg(1, i, quiet ? 0x40 : 0);
    if (!quiet && ok) ok = reg(0, 65, 0) && reg(0, 64, 0);
    return ok;
}

static bool codec_start(void) {
    i2c_master_bus_handle_t bus;
    const i2c_master_bus_config_t config = {
        .i2c_port = I2C_NUM_0, .clk_source = I2C_CLK_SRC_DEFAULT,
        .sda_io_num = 5, .scl_io_num = 6, .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    const i2c_device_config_t device = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = 0x18,
        .scl_speed_hz = 100000,
    };
    if (i2c_new_master_bus(&config, &bus) != ESP_OK ||
        i2c_master_bus_add_device(bus, &device, &codec) != ESP_OK) return false;
    if (!mute(true)) return false;
    return reg(1, 14, 8) && reg(1, 15, 8) && mute(true);
}

void audio_start(void) {
    // The XMOS supplies the clocks. Keep DOUT driven with zeroes even at idle.
    i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_SLAVE);
    channel.auto_clear = true;
    ESP_ERROR_CHECK(i2s_new_channel(&channel, &tx, &rx));
    i2s_std_config_t bus = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(16000),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {.mclk = 9, .bclk = 8, .ws = 7, .dout = 43, .din = 44},
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(tx, &bus));
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx, &bus));
    ESP_ERROR_CHECK(i2s_channel_enable(tx));
    ESP_ERROR_CHECK(i2s_channel_enable(rx));
    playback_ready = codec_start();
    if (playback_ready) ESP_LOGI("audio", "AIC3204 idle mute applied");
    else ESP_LOGW("audio", "Codec did not confirm mute commands. Playback disabled");
}

bool audio_read(int32_t *stereo, size_t frames) {
    size_t n = 0, bytes = frames * 8;
    return i2s_channel_read(rx, stereo, bytes, &n, 500) == ESP_OK && n == bytes;
}

bool audio_play(const int16_t *pcm, size_t samples) {
    if (!playback_ready || !samples) return false;
    bool ok = mute(false);
    while (ok && samples) {
        size_t n = samples < 256 ? samples : 256;
        for (size_t i = 0; i < n; ++i) {
            // Start playback 12 dB below full level.
            output[2*i] = output[2*i+1] = (int32_t)pcm[i] * 16384;
        }
        size_t sent = 0;
        ok = i2s_channel_write(tx, output, n * 8, &sent, 500) == ESP_OK && sent == n * 8;
        pcm += n;
        samples -= n;
    }
    memset(output, 0, sizeof(output));
    vTaskDelay(pdMS_TO_TICKS(120));
    if (!mute(true) && !mute(true)) {
        playback_ready = false;
        ESP_LOGE("audio", "Mute failed. Further playback disabled");
    }
    return ok && playback_ready;
}
