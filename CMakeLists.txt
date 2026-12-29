cmake_minimum_required(VERSION 3.16)
option(P4_LINK_FX "Build the coffee scale" ON)
if(NOT P4_LINK_FX)
    message(FATAL_ERROR "This source tree includes only the coffee scale target")
endif()
# Only build what the firmware needs (keeps the build small and fast).
set(COMPONENTS main)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(p4_link_r1)
