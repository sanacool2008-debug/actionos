#include "bsp/esp-bsp.h"
#include "esp_err.h"

#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

void actionos_start(void);
void actionos_open(int page);
void menu_frame(char *line);

// A single newline-delimited command from the host console bridge.
static void listen_for_screen(void) {
    char line[160];
    size_t used = 0;
    while (1) {
        int c = getchar();
        if (c == EOF) {
            clearerr(stdin);
            vTaskDelay(pdMS_TO_TICKS(30));
        } else if (c == '\n' || c == '\r') {
            line[used] = 0;
            int page;
            char extra;
            if (sscanf(line, "SCREEN %2d%c", &page, &extra) == 1 && bsp_display_lock(500)) {
                actionos_open(page);
                bsp_display_unlock();
            }
            else if (used && bsp_display_lock(500)) {
                menu_frame(line);
                bsp_display_unlock();
            }
            used = 0;
        } else if (used < sizeof(line) - 1) {
            line[used++] = (char)c;
        }
    }
}

void app_main(void) {
    lv_display_t *display = bsp_display_start();
    ESP_ERROR_CHECK(display ? ESP_OK : ESP_FAIL);
    ESP_ERROR_CHECK(bsp_display_lock(0) ? ESP_OK : ESP_ERR_TIMEOUT);
    actionos_start();
    bsp_display_unlock();
    ESP_ERROR_CHECK(bsp_display_backlight_on());
    listen_for_screen();
}
