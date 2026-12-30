# coffee-watch b8a706aa107bc796a2aaa040d6094acb341bf632 supplies the
# owner's BLE configuration and protocol implementation, never modified in place.
set(fw "$ENV{COFFEE_WATCH_DIR}/firmware")
set(rs "${fw}/components/difluid_rs")
set(bm "${fw}/components/timemore_bm2")
set(upstream "${fw}/demo/main/transport.c")
if(NOT EXISTS "${upstream}")
    message(FATAL_ERROR "Set COFFEE_WATCH_DIR to the pinned coffee-watch checkout")
endif()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${upstream}")
file(READ "${upstream}" transport)
# Scale discovery is optional. The C6 does not own the load cells on the final board.
string(REPLACE "wifi_setup_synced(own_type);transport_find_scale();" "wifi_setup_synced(own_type);" adapter "${transport}")
if(adapter STREQUAL transport)
    message(FATAL_ERROR "Use the pinned version of coffee-watch")
endif()
# ESP-IDF also parses this in script mode to discover dependencies.
# Only the real configure pass has a component build directory.
if(NOT CMAKE_BUILD_EARLY_EXPANSION)
    file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/transport.c" "${adapter}")
endif()
set(srcs bridge.c)
if(CONFIG_FLOAT_C6_POWER)
    list(APPEND srcs c6_power.c)
endif()
idf_component_register(SRCS ${srcs} ../../common/link.c ../../common/sdio_link.c ../../common/wire.c
    "${CMAKE_CURRENT_BINARY_DIR}/transport.c" "${rs}/difluid_rs.c" "${bm}/timemore_bm2.c"
    INCLUDE_DIRS "." "../../common" "${rs}/include" "${bm}/include"
    PRIV_REQUIRES esp_driver_sdio bt esp_timer mbedtls nvs_flash esp_driver_uart esp_driver_gpio esp_hw_support soc)
