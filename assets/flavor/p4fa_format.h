#pragma once
#include <stdint.h>

#define P4FA_MAGIC_0 'P'
#define P4FA_MAGIC_1 '4'
#define P4FA_MAGIC_2 'F'
#define P4FA_MAGIC_3 'A'
#define P4FA_VERSION 1

typedef enum {
    P4FA_FMT_BGRA8888 = 1, // Little-endian [B,G,R,A], native for ESP32-P4X PPA ARGB8888
    P4FA_FMT_RGB565A8 = 2, // Compact: uint16_t RGB565 plane followed by uint8_t A8 plane
} p4fa_pixel_fmt_t;

typedef enum {
    P4FA_ROLE_BED    = 0,  // Universal fallback backdrop (coffee_aroma)
    P4FA_ROLE_FLOW   = 1,  // Wide background, such as honey or tea mist
    P4FA_ROLE_HERO   = 2,  // Primary still-life subject (full-bleed overlapping cluster)
    P4FA_ROLE_ACCENT = 3,  // Airy floral/foliage/crystal bridging seams in foreground
} p4fa_role_t;

#define P4FA_FLAG_FRONT_VEIL (1u << 0)

typedef struct __attribute__((packed)) {
    char     magic[4];   // "P4FA"
    uint8_t  version;    // P4FA_VERSION (1)
    uint8_t  pixel_fmt;  // p4fa_pixel_fmt_t
    uint8_t  role;       // p4fa_role_t
    uint8_t  flags;      // P4FA_FLAG_*
    uint16_t width;      // Sprite width in pixels
    uint16_t height;     // Sprite height in pixels
    uint8_t  tint_r;     // Dominant warm tint R (0..255)
    uint8_t  tint_g;     // Dominant warm tint G (0..255)
    uint8_t  tint_b;     // Dominant warm tint B (0..255)
    uint8_t  reserved;   // 0
} p4fa_header_t;

#ifdef __cplusplus
static_assert(sizeof(p4fa_header_t) == 16, "p4fa_header_t must be 16 bytes");
#else
_Static_assert(sizeof(p4fa_header_t) == 16, "p4fa_header_t must be 16 bytes");
#endif
