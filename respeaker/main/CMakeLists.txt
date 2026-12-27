idf_component_register(SRCS "main.c" "audio.c"
    INCLUDE_DIRS "."
    REQUIRES esp_driver_i2s esp_driver_i2c esp_driver_gpio led_strip esp-sr esp_timer mbedtls)
