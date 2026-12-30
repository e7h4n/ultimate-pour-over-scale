# Use the pinned coffee-watch checkout without modifying it.
set(fw "$ENV{COFFEE_WATCH_DIR}/firmware")
set(rs "${fw}/components/difluid_rs")
set(upstream "${fw}/demo/main/transport.c")
set(adapter "${CMAKE_CURRENT_SOURCE_DIR}/rs_transport.py")
set(transport "${CMAKE_CURRENT_BINARY_DIR}/rs_transport.c")
if(NOT EXISTS "${upstream}")
    message(FATAL_ERROR "Set COFFEE_WATCH_DIR to coffee-watch b8a706a")
endif()
if(NOT CMAKE_BUILD_EARLY_EXPANSION)
    if(NOT CONFIG_FLOAT_A5_R3)
        message(FATAL_ERROR "Select the C6-R3 power supervisor profile")
    endif()
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${upstream}" "${adapter}")
    execute_process(COMMAND "${PYTHON}" "${adapter}" "${upstream}" "${transport}"
                    COMMAND_ERROR_IS_FATAL ANY)
endif()
idf_component_register(SRCS bridge.c c6_power.c ../../common/sdio_link.c ../../common/sdio_slot.c
    "${transport}" "${rs}/difluid_rs.c"
    INCLUDE_DIRS "." "../../common" "${rs}/include"
    PRIV_REQUIRES esp_driver_sdio bt esp_timer mbedtls nvs_flash esp_driver_gpio esp_hw_support soc)
