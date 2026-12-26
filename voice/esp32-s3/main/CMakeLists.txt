set(EI "${CMAKE_CURRENT_LIST_DIR}/../ei")
set(SDK "${EI}/edge-impulse-sdk")
if(NOT EXISTS "${EI}/model-parameters/model_metadata.h")
    message(FATAL_ERROR "Extract the Sarvam C++ ZIP into esp32-s3/ei first")
endif()
file(GLOB_RECURSE EI_SRC
    "${EI}/tflite-model/*.cpp"
    "${SDK}/dsp/*.cpp"
    "${SDK}/tensorflow/*.cc"
    "${SDK}/tensorflow/*.cpp"
    "${SDK}/tensorflow/*.c"
    "${SDK}/porting/espressif/ei_classifier_porting.cpp"
    "${SDK}/porting/espressif/debug_log.cpp")
idf_component_register(
    SRCS
        "main.c"
        "wake.cpp"
        ${EI_SRC}
    INCLUDE_DIRS "." "${EI}" "${SDK}" "${SDK}/porting"
    REQUIRES
        esp_driver_i2s
        esp_driver_i2c
        esp_driver_gpio
        esp_http_client
        esp_wifi
        esp_event
        esp_netif
        nvs_flash
        json
        mbedtls
        esp_timer
        led_strip
)
target_compile_definitions(${COMPONENT_LIB} PRIVATE
    EI_PORTING_ESPRESSIF=1 EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN=0 EIDSP_USE_ESP_DSP=0)
set_source_files_properties(${EI_SRC} PROPERTIES COMPILE_OPTIONS "-Wno-error")
set_source_files_properties("${SDK}/porting/espressif/ei_classifier_porting.cpp"
    PROPERTIES COMPILE_DEFINITIONS "portTICK_RATE_MS=portTICK_PERIOD_MS")
set_source_files_properties(wake.cpp PROPERTIES COMPILE_OPTIONS
    "-Wno-error=uninitialized;-Wno-error=maybe-uninitialized")
