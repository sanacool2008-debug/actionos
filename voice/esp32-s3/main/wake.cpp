#include "wake.h"
#include <string.h>
#include <stdio.h>
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "edge-impulse-sdk/classifier/ei_run_classifier.h"

static_assert(EI_CLASSIFIER_FREQUENCY == 16000 && EI_CLASSIFIER_RAW_SAMPLES_PER_FRAME == 1);
static_assert(EI_CLASSIFIER_SLICE_SIZE % WAKE_CHUNK == 0);
static int16_t slice[EI_CLASSIFIER_SLICE_SIZE];
static size_t filled;
static unsigned warmup;
static float recent[EI_CLASSIFIER_SLICES_PER_MODEL_WINDOW];
static size_t recent_idx;
static int16_t win[EI_CLASSIFIER_RAW_SAMPLE_COUNT];
static size_t win_idx;
static TickType_t last_dump;

static int read_pcm(size_t offset, size_t length, float *out) {
    for (size_t i = 0; i < length; ++i) out[i] = slice[offset + i];
    return 0;
}

static void dump_window(void) {
    /* The mic heard something that scored like the wake word: stream the last
     * full 1 s window as base64 so the host can decode and play it. */
    int16_t *tmp = (int16_t *)heap_caps_malloc(sizeof(win), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!tmp) return;
    size_t tail = EI_CLASSIFIER_RAW_SAMPLE_COUNT - win_idx;
    memcpy(tmp, win + win_idx, tail * sizeof(int16_t));
    memcpy(tmp + tail, win, win_idx * sizeof(int16_t));

    static const char b64[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const uint8_t *raw = (const uint8_t *)tmp;
    size_t total = sizeof(win);
    printf("AUDIODUMP_BEGIN %u\n", (unsigned)total);
    char line[97];
    for (size_t i = 0; i < total; i += 54) {
        size_t n = total - i < 54 ? total - i : 54;
        size_t o = 0;
        for (size_t j = 0; j < n; j += 3) {
            uint32_t v = (uint32_t)raw[i + j] << 16;
            if (j + 1 < n) v |= (uint32_t)raw[i + j + 1] << 8;
            if (j + 2 < n) v |= raw[i + j + 2];
            line[o++] = b64[(v >> 18) & 63];
            line[o++] = b64[(v >> 12) & 63];
            line[o++] = (j + 1 < n) ? b64[(v >> 6) & 63] : '=';
            line[o++] = (j + 2 < n) ? b64[v & 63] : '=';
        }
        line[o] = '\0';
        printf("AD:%s\n", line);
    }
    printf("AUDIODUMP_END\n");
    fflush(stdout);
    free(tmp);
}

void wake_reset(void) {
    filled = 0;
    warmup = EI_CLASSIFIER_SLICES_PER_MODEL_WINDOW - 1;
    for (size_t i = 0; i < EI_CLASSIFIER_SLICES_PER_MODEL_WINDOW; ++i) recent[i] = 0.0f;
    recent_idx = 0;
    run_classifier_init();
}

bool wake_detect(const int16_t *pcm) {
    memcpy(win + win_idx, pcm, WAKE_CHUNK * sizeof(*pcm));
    win_idx += WAKE_CHUNK;
    if (win_idx >= EI_CLASSIFIER_RAW_SAMPLE_COUNT) win_idx = 0;

    memcpy(slice + filled, pcm, WAKE_CHUNK * sizeof(*pcm));
    filled += WAKE_CHUNK;
    if (filled < EI_CLASSIFIER_SLICE_SIZE) return false;
    filled = 0;
    signal_t signal{};
    signal.total_length = EI_CLASSIFIER_SLICE_SIZE;
    signal.get_data = read_pcm;
    ei_impulse_result_t result{};
    auto err = run_classifier_continuous(&signal, &result, false);
    if (err != EI_IMPULSE_OK) {
        ESP_LOGE("wake", "Inference failed (%d)", (int)err);
        wake_reset();
        return false;
    }
    if (warmup) {
        --warmup;
        return false;
    }
    float sarvam = 0.0f;
    for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; ++i) {
        const auto &prediction = result.classification[i];
        if (prediction.label && strcmp(prediction.label, "sarvam") == 0) {
            sarvam = prediction.value;
            ESP_LOGI("wake", "score sarvam=%.3f", sarvam);
        }
    }
    recent[recent_idx] = sarvam;
    recent_idx = (recent_idx + 1) % EI_CLASSIFIER_SLICES_PER_MODEL_WINDOW;
    float best = recent[0];
    for (size_t i = 1; i < EI_CLASSIFIER_SLICES_PER_MODEL_WINDOW; ++i)
        if (recent[i] > best) best = recent[i];
    if (best >= 0.45f && (xTaskGetTickCount() - last_dump) >= pdMS_TO_TICKS(2500)) {
        last_dump = xTaskGetTickCount();
        dump_window();
    }
    if (best >= 0.55f) {
        ESP_LOGI("wake", "Sarvam detected (%.3f)", best);
        return true;
    }
    return false;
}
