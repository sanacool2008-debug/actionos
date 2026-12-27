#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
void audio_start(void);
bool audio_read(int32_t *stereo, size_t frames);
bool audio_play(const int16_t *pcm, size_t samples);
