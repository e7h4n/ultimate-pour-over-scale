/* SPDX-License-Identifier: Apache-2.0
 * What the coffee scale does, whatever it looks like: four states and two buttons.
 *
 *   FLOW_IDLE  a plain scale with a stopwatch.
 *              left: start / pause the stopwatch; left long: stopwatch back to 0
 *              right: tare, tap again at zero to store a stable dose; right long: off
 *              Somebody pours while the stopwatch stands at 0: -> FLOW_BREW. (With the stopwatch in use the scale
 *              stays a plain scale, whatever is poured.)
 *   FLOW_BREW  the scale follows the brew by itself: clock, water, what has come out.
 *              the dripper or the server is lifted, or left: -> FLOW_DONE
 *              left long: it was no brew -> FLOW_IDLE
 *              right, as long as nothing has come out: it was ground coffee, not water: tare, -> FLOW_IDLE
 *              right long: off
 *   FLOW_DONE  the numbers of the brew; waits for the strength of the brew (TDS), which may never come.
 *              left long: -> FLOW_IDLE, stopwatch at 0, scale at 0
 *              right long: off
 *   FLOW_OFF   any button: -> FLOW_IDLE
 *
 * The tare also tells the dose: what lay on the scale at that moment, if it weighs like a dose of ground coffee.
 * Nothing here knows about load cells or pictures: the measurements come in with flow_tick(), what was noticed in
 * them (somebody pours, something was lifted) with flow_event(). */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define FLOW_LONG_PRESS 0.8f /* seconds: a long press of the left button */
#define FLOW_OFF_PRESS 2.0f  /* seconds: the long press of the right button that switches off */
// Persistent doses use decigrams. The paired ADC channels use centigrams.
#define FLOW_DOSE_MIN_DG 50
#define FLOW_DOSE_MAX_DG 400
#define FLOW_DOSE_MIN (FLOW_DOSE_MIN_DG / 10.f)
#define FLOW_DOSE_MAX (FLOW_DOSE_MAX_DG / 10.f)
#define FLOW_OUT_LOCK_CG 100
#define FLOW_OUT_LOCK (FLOW_OUT_LOCK_CG / 100.f) /* grams that prevent a right tap from cancelling a brew */
#define FLOW_IDLE_OFF 600.0f /* seconds without a press or a change of state: off (not while brewing) */

// Hold the initial button across slides and short gaps in the touch reports.
typedef struct { int button, released; } flow_touch_t;
static inline int flow_touch(flow_touch_t *touch, int side)
{
    if (side) {
        if (!touch->button) touch->button = side;
        touch->released = 0;
    } else if (touch->button && ++touch->released >= 3) {
        touch->button = 0;
    }
    return touch->button;
}

typedef enum { FLOW_IDLE, FLOW_BREW, FLOW_DONE, FLOW_OFF } flow_state_t;

typedef enum {
    FLOW_LEFT,       /* the left button, pressed short */
    FLOW_LEFT_LONG,  /* ... held for FLOW_LONG_PRESS */
    FLOW_RIGHT,      /* the right button, pressed short */
    FLOW_RIGHT_LONG, /* ... held for FLOW_OFF_PRESS */
    FLOW_POUR,       /* somebody pours; value: for how many seconds already */
    FLOW_BREW_END,   /* the dripper or the server was lifted */
    FLOW_HOT_RESUME, /* dripper returned in FLOW_DONE -> resume brew */
    FLOW_DOSE_TAP,   /* user tapped weight digit in FLOW_IDLE -> lock dose */
    FLOW_TDS,        /* the strength of the brew was measured; value: percent */
} flow_event_t;

typedef struct {
    flow_state_t state;
    float since;    /* seconds in this state */
    float quiet;    /* seconds since the last press or change of state */
    float timer;    /* the stopwatch of FLOW_IDLE, seconds */
    bool timer_run;
    float zero;     /* the reading that is shown as 0 */
    float dose;     /* grams of ground coffee */
    uint16_t saved_dg;  /* 0 means no stored preference, independently of this cup */
    uint16_t pending_dg, writing_dg;
    bool valid, stable, out_locked;
    bool save_requested;
    float feedback;     /* positive: committed, negative: write failed, seconds left */
    float brew_t;   /* brew clock, seconds; stands still in FLOW_DONE */
    float tds;      /* percent; 0 = not measured */
    float tds_since;
    bool tared;     /* the scale was tared since the last flow_tick() began */
    int press;      /* the button that is held: 0 = none, 1 = left, 2 = right */
    float press_t;  /* for how long */
    bool press_done; /* it has had its effect already */
    float reading, out; /* as given to the last flow_tick() */
} flow_t;

/** `dose`: grams of ground coffee to assume until a tare tells. */
void flow_init(flow_t *f, float dose);
/** Once per picture. `reading`: grams on both load cells together; `out`: grams that have arrived in the server
 *  during this brew; `press`: the button that is held now (0 = none, 1 = left, 2 = right). */
void flow_tick(flow_t *f, float dt, float reading, float out, int press);
/** True when the event did something in the state the scale is in. */
bool flow_event(flow_t *f, flow_event_t e, float value);

/* Called by the control task only. A successful completion can arrive after a page change. */
void flow_saved(flow_t *f, uint16_t dg, bool success);
void flow_quality(flow_t *f, bool valid, bool stable);
