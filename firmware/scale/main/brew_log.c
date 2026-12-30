// SPDX-License-Identifier: Apache-2.0
#include "brew_log.h"
#include <fcntl.h>
#include <inttypes.h>
#include <unistd.h>

brew_event_t brew_event(const scale_t *s, input_pair_t sample)
{
    bool automatic = s->f.state == FLOW_DONE && s->duo.phase == CW_DUO_ENDED;
    return (brew_event_t){
        .sample = sample, .onset_us = s->onset_us, .cup = s->cup,
        .state = s->f.state, .interrupted = s->interrupted,
        .automatic = automatic, .end_us = automatic ? s->duo.end_us : sample.us,
        .zero = {s->duo.zero[0], s->duo.zero[1]},
        .water = s->water, .out = s->out,
        .dose_dg = (uint16_t)(s->f.dose * 10.f + 0.5f),
        .tds_milli = (uint32_t)(s->f.tds * 1000.f + 0.5f)
    };
}

static bool sync_log(brew_log_t *l, int64_t us)
{
    l->last_sync = us;
    return !ferror(l->file) && fflush(l->file) == 0 && fsync(fileno(l->file)) == 0;
}

static bool close_log(brew_log_t *l)
{
    FILE *f = l->file;
    l->file = NULL;
    return !f || fclose(f) == 0;
}

static bool sample_row(brew_log_t *l, input_pair_t p)
{
    l->gap |= p.gap;
    return fprintf(l->file, "sample,%"PRId64",%c,%"PRId32",%"PRId32",%"PRId64",%"PRId64",%d,,,,,,,,%d\n",
                   p.us, p.source, p.a, p.b, p.filter_us, p.server_us, p.valid, p.gap) > 0;
}

static bool open_log(brew_log_t *l, const brew_event_t *e, const char *dir)
{
    char path[64];
    if (!dir) return false;
    int n = snprintf(path, sizeof path, "%s/%08"PRIX32".CSV", dir, e->cup);
    if (n < 0 || (size_t)n >= sizeof path) return false;
    int fd = open(path, O_CREAT | O_EXCL | O_WRONLY, 0666);
    if (fd < 0) return false;
    l->file = fdopen(fd, "w");
    if (!l->file) {
        close(fd);
        return false;
    }
    if (fputs("event,us,source,a_cg,server_cg,filter_us,server_us,valid,dose_dg,zero_total_cg,"
              "zero_server_cg,water_cg,out_cg,tds_milli_pct,interrupted,gap\n", l->file) < 0 ||
        fprintf(l->file, "start,%"PRId64",,,,,,,%u,%"PRId32",%"PRId32",,,,,\n",
                e->onset_us, e->dose_dg, e->zero[0], e->zero[1]) < 0) return false;

    // Confirmation lags the first rise. Replay the original paired readings
    // from that edge, independently of the screen's 720-point history.
    l->gap = e->sample.us != e->onset_us;
    for (unsigned i = l->count; i; --i) {
        input_pair_t p = l->history[(l->next + CW_POUR_WEIGHTS - i) % CW_POUR_WEIGHTS];
        if (p.us < e->onset_us) continue;
        if (p.us == e->onset_us) l->gap = false;
        if (!sample_row(l, p)) return false;
    }
    return true;
}

static bool write_event(brew_log_t *l, const brew_event_t *e, const char *dir)
{
    const input_pair_t p = e->sample;
    bool start = e->state == FLOW_BREW && l->cup != e->cup;
    if (start) {
        l->cup = e->cup;
        l->done = l->interrupted = false;
        if (!close_log(l) || !open_log(l, e, dir)) return false;
        l->count = 0;
    }
    if (e->state == FLOW_IDLE && p.source) {
        l->history[l->next] = p;
        l->next = (l->next + 1) % CW_POUR_WEIGHTS;
        if (l->count < CW_POUR_WEIGHTS) ++l->count;
    }
    if (!l->file) return true;
    l->gap |= p.gap;
    if (!l->done) {
        if (p.source && !sample_row(l, p)) return false;
        bool interrupted = e->interrupted && !l->interrupted;
        if (interrupted) {
            l->interrupted = true;
            if (fprintf(l->file, "interrupt,%"PRId64",,,,,,,,,,,,,1,%d\n", p.us, l->gap) < 0) return false;
        }
        if (e->state == FLOW_BREW)
            return (!start && !interrupted && p.us - l->last_sync < 1000000) || sync_log(l, p.us);
        const char *kind = e->state != FLOW_DONE ? "abort" : e->automatic ? "lift" : "manual";
        if (fprintf(l->file, "%s,%"PRId64",,,,,,,,,,%"PRId32",%"PRId32",,%d,%d\n",
                    kind, e->end_us, e->water, e->out, l->interrupted, l->gap) < 0 ||
            !sync_log(l, p.us)) return false;
        l->done = true;
    }
    if (e->state != FLOW_DONE) return close_log(l);
    if (!e->tds_milli) return true;
    if (fprintf(l->file, "tds,%"PRId64",,,,,,,,,,,,%"PRIu32",,%d\n", p.us, e->tds_milli, l->gap) < 0 ||
        !sync_log(l, p.us)) return false;
    return close_log(l);
}

bool brew_log_write(brew_log_t *l, const brew_event_t *e, const char *dir)
{
    if (write_event(l, e, dir)) return true;
    close_log(l);
    return false;
}
