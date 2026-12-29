get_filename_component(root "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
set(src "${root}/main")
set(sim "${root}/tools/sim")
set(fx "${CMAKE_BINARY_DIR}/celadon")
idf_component_register(
    SRCS mono.c "${fx}/fx_neon.c" "${fx}/fx_common.c" "${src}/flow.c" "${sim}/fx_demo.c"
         "${src}/render.c" "${src}/p4_link_panel.c" "${src}/gt9886.c" "${src}/ram_build.c"
    INCLUDE_DIRS "." "${src}" "${sim}"
    PRIV_REQUIRES esp_lcd esp_driver_gpio esp_driver_i2c esp_hw_support esp_timer hal soc)
if(NOT CONFIG_APP_BUILD_TYPE_RAM OR NOT CONFIG_IDF_TARGET_ESP32P4 OR CONFIG_ESP32P4_SELECTS_REV_LESS_V3)
    message(FATAL_ERROR "The celadon demo requires a P4 v3.x RAM build")
endif()
set_source_files_properties("${fx}/fx_common.c" "${fx}/fx_neon.c" PROPERTIES COMPILE_OPTIONS "-O2;-ffast-math")
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_flash_init_default_chip"
                      "-u __wrap_esp_flash_init_default_chip")
