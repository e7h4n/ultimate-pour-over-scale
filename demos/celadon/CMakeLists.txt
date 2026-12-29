cmake_minimum_required(VERSION 3.16)
set(COMPONENTS main)
set(IDF_TARGET esp32p4)
get_filename_component(scale_root "${CMAKE_CURRENT_LIST_DIR}/../.." ABSOLUTE)
set(SDKCONFIG_DEFAULTS "${scale_root}/sdkconfig.defaults;${scale_root}/sdkconfig.ram")
set(SDKCONFIG "${CMAKE_BINARY_DIR}/sdkconfig")

set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
    prepare.sh main/celadon.patch "${scale_root}/main/fx_common.c" "${scale_root}/main/fx_neon.c")
execute_process(COMMAND sh "${CMAKE_CURRENT_LIST_DIR}/prepare.sh" "${CMAKE_BINARY_DIR}/celadon"
                RESULT_VARIABLE prepared)
if(NOT prepared EQUAL 0)
    message(FATAL_ERROR "Could not prepare the celadon renderer")
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(celadon)
