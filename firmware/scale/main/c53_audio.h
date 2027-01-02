/* SPDX-License-Identifier: Apache-2.0
 * Float C5.3 I2S Class-D Audio Driver (U15 = NS4168 -> J7 speaker).
 * Note: C5.3 hardware has speaker output only (no microphone IC on Main or Rear PCB).
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    C53_CUE_NONE = 0,
    C53_CUE_WAKE,        /* Soft ascending two-tone chime */
    C53_CUE_TARE,        /* Subtle crisp drop click */
    C53_CUE_DOSE_LOCK,   /* Warm confirmation chime on digit tap */
    C53_CUE_NFC_OK,      /* Gentle harmonic chord on bean recognized */
    C53_CUE_BREW_START,  /* Soft water-drop tone */
    C53_CUE_EVENT_MARK,  /* Muted tick on VALVE / SWIRL / STIR / TOP-DOSE */
    C53_CUE_BREW_DONE,   /* Calm resolving cadence */
    C53_CUE_TDS_OK,      /* Crystal ping when DiFluid RS reports TDS */
    C53_CUE_LOW_BATT     /* Gentle double low-voltage alert */
} c53_audio_cue_t;

void c53_audio_init(void);
void c53_audio_play(c53_audio_cue_t cue);
void c53_audio_set_muted(bool muted);
bool c53_audio_is_muted(void);
void c53_audio_stop(void);

#ifdef __cplusplus
}
#endif
