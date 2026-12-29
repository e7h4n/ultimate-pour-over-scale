if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/float_pie.S")
    set(pie_source float_pie.S)
endif()
idf_component_register(
    SRCS fx_main.c fx_common.c flow.c fx_neon.c p4_link_panel.c gt9886.c render.c
         scale.c cw/duo.c cw/pour.c dose.c inputs.c ../common/wire.c ../common/link.c ram_build.c ram_guard.c ${pie_source}
    INCLUDE_DIRS "." "cw" "../common"
    PRIV_REQUIRES esp_lcd esp_driver_gpio esp_driver_i2c esp_driver_uart esp_hw_support esp_timer esp_pm hal soc)
if(NOT CONFIG_APP_BUILD_TYPE_RAM OR NOT CONFIG_PM_ENABLE OR CONFIG_ESP32P4_SELECTS_REV_LESS_V3 OR NOT CONFIG_IDF_TARGET_ESP32P4 OR CONFIG_FLOAT_UART1)
    message(FATAL_ERROR "Float benchmark requires the RAM profile with PM, P4 v3.x and console I/O")
endif()
set_source_files_properties(fx_common.c fx_neon.c PROPERTIES COMPILE_OPTIONS "-O2;-ffast-math")
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_flash_init_default_chip"
                          "-u __wrap_esp_flash_init_default_chip")
if(pie_source)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE FLOAT_PIE=1)
endif()
# Counterfactual: keep panel timing unchanged but present one new picture every two refreshes.
if(FLOAT_HALF_RATE)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE FLOAT_HALF_RATE=1)
endif()
