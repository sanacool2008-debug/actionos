#include "wake.h"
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

bool wake_detect(const int16_t *pcm) {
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
    for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; ++i) {
        const auto &prediction = result.classification[i];
        if (prediction.label && strcmp(prediction.label, "sarvam") == 0) {
            ESP_LOGI("wake", "score sarvam=%.3f", prediction.value);
        }
    }
    for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; ++i) {
        const auto &prediction = result.classification[i];
        if (prediction.label && strcmp(prediction.label, "sarvam") == 0 &&
            prediction.value >= 0.85f) {
            ESP_LOGI("wake", "Sarvam detected (%.3f)", prediction.value);
            return true;
        }
    }
    return false;
}
