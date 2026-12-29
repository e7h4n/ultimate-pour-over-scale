#pragma once
#include <stdlib.h>
#define MALLOC_CAP_SPIRAM 1
#define MALLOC_CAP_INTERNAL 2
#define MALLOC_CAP_8BIT 4
#define heap_caps_get_free_size(k) 0
#define heap_caps_get_minimum_free_size(k) 0
#define heap_caps_get_largest_free_block(k) 0
#define heap_caps_malloc(n,k) malloc(n)
