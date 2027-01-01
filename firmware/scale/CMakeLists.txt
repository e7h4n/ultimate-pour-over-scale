cmake_minimum_required(VERSION 3.16)
# Only build what the firmware needs (keeps the build small and fast).
set(COMPONENTS main)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(float35_p4_r4d)
