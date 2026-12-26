#include "wake.h"
#include <stdio.h>
#include "mbedtls/base64.h"
#include "esp_timer.h"
#include <string.h>
#include "esp_log.h"
#include "edge-impulse-sdk/classifier/ei_run_classifier.h"

static_assert(EI_CLASSIFIER_FREQUENCY == 16000 && EI_CLASSIFIER_RAW_SAMPLES_PER_FRAME == 1);
static_assert(EI_CLASSIFIER_SLICE_SIZE % WAKE_CHUNK == 0);
static int16_t slice[EI_CLASSIFIER_SLICE_SIZE];
static size_t filled;
static unsigned warmup;
static int read_pcm(size_t offset, size_t length, float *out) {
    for (size_t i = 0; i < length; ++i) out[i] = slice[offset + i];
    return 0;
}

void wake_reset(void) {
    filled = 0;
    warmup = EI_CLASSIFIER_SLICES_PER_MODEL_WINDOW - 1;
    run_classifier_init();
}

#ifdef CONFIG_EDGE_FSC_WAKE_ONLY
// Diagnostic branch only. Keep the last second in chronological order.
static int16_t window[EI_CLASSIFIER_RAW_SAMPLE_COUNT];
static int read_window(size_t offset, size_t length, float *out) {
    for (size_t i = 0; i < length; ++i) out[i] = window[offset + i];
    return 0;
}

static void capture_once(float score) {
    static bool sent;
    if (sent || score < 0.90f || esp_timer_get_time() < 15000000) return;
    sent = true;
    printf("PCM_BEGIN %.3f %u\n", score, (unsigned)sizeof(window));
    const unsigned char *data = reinterpret_cast<const unsigned char *>(window);
    for (size_t pos = 0; pos < sizeof(window); pos += 60) {
        unsigned char encoded[81];
        size_t count = sizeof(window) - pos;
        size_t written = 0;
        if (mbedtls_base64_encode(encoded, sizeof(encoded), &written, data + pos,
                                  count < 60 ? count : 60) != 0) break;
        printf("PCM %u %s\n", (unsigned)pos, reinterpret_cast<char *>(encoded));
    }
    printf("PCM_END\n");
    fflush(stdout);
    signal_t full{};
    full.total_length = EI_CLASSIFIER_RAW_SAMPLE_COUNT;
    full.get_data = read_window;
    ei_impulse_result_t replay{};
    if (run_classifier(&full, &replay, false) == EI_IMPULSE_OK) {
        for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; ++i) {
            printf("REPLAY %s %.3f\n", replay.classification[i].label, replay.classification[i].value);
        }
    }
    fflush(stdout);
    wake_reset();
}
#endif

bool wake_detect(const int16_t *pcm) {
    memcpy(slice + filled, pcm, WAKE_CHUNK * sizeof(*pcm));
    filled += WAKE_CHUNK;
    if (filled < EI_CLASSIFIER_SLICE_SIZE) return false;
    filled = 0;
#ifdef CONFIG_EDGE_FSC_WAKE_ONLY
    memmove(window, window + EI_CLASSIFIER_SLICE_SIZE, sizeof(window) - sizeof(slice));
    memcpy(window + EI_CLASSIFIER_RAW_SAMPLE_COUNT - EI_CLASSIFIER_SLICE_SIZE, slice, sizeof(slice));
#endif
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
    float negative_best = 0.0f;
    for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; ++i) {
        const auto &prediction = result.classification[i];
        if (!prediction.label) continue;
        if (strcmp(prediction.label, "sarvam") == 0) {
            sarvam = prediction.value;
        } else if (prediction.value > negative_best) {
            negative_best = prediction.value;
        }
    }
    ESP_LOGI("wake", "scores sarvam=%.3f negative=%.3f dsp=%dms nn=%dms",
             sarvam, negative_best, (int)result.timing.dsp, (int)result.timing.classification);
    if (sarvam >= 0.70f && sarvam > negative_best) {
#ifdef CONFIG_EDGE_FSC_WAKE_ONLY
        capture_once(sarvam);
#else
        ESP_LOGI("wake", "Sarvam detected (%.3f)", sarvam);
#endif
        return true;
    }
    return false;
}
