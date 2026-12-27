idf_component_register(SRCS "main.c" "ui.c"
    INCLUDE_DIRS "."
    EMBED_FILES "home.bin" "inner.bin"
    REQUIRES lvgl esp32_p4_s070_wba)
