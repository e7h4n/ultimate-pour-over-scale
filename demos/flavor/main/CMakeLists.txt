set(drivers "${CMAKE_CURRENT_LIST_DIR}/../../../main")
idf_component_register(
    SRCS flavor.c "${drivers}/p4_link_panel.c" "${drivers}/gt9886.c" "${drivers}/ram_build.c"
    INCLUDE_DIRS "." "${drivers}"
    PRIV_REQUIRES esp_lcd esp_driver_gpio esp_driver_i2c esp_driver_uart esp_hw_support esp_timer hal soc)
if(NOT CONFIG_APP_BUILD_TYPE_RAM OR NOT CONFIG_IDF_TARGET_ESP32P4 OR CONFIG_ESP32P4_SELECTS_REV_LESS_V3)
    message(FATAL_ERROR "The flavor demo requires a P4 v3.x RAM build")
endif()
set_source_files_properties(flavor.c PROPERTIES COMPILE_OPTIONS "-O2")
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_flash_init_default_chip"
                      "-u __wrap_esp_flash_init_default_chip")
