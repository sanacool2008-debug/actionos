#pragma once
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
enum { WAKE_CHUNK = 400 }; // 25 ms between button checks
void wake_reset(void);
bool wake_detect(const int16_t *pcm);
#ifdef __cplusplus
}
#endif
