// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

void a5_console_start(void);

typedef struct { char s[40]; unsigned n; bool bad; } a5_line;
#define A5_REPLY_SIZE 72

/* Read-only line protocol. No bootloader commands or shared scale state. */
static inline bool a5_rx(a5_line *l, unsigned char c, unsigned revision,
                         char reply[A5_REPLY_SIZE])
{
    if (c == '\r') return false;
    if (c != '\n') {
        if (l->n == sizeof l->s - 1 || c < 32 || c > 126) l->bad = true;
        if (!l->bad) l->s[l->n++] = (char)c;
        return false;
    }
    l->s[l->n] = 0;
    bool send = l->n != 0 || l->bad;
    if (!l->bad && !strcmp(l->s, "PING")) {
        strcpy(reply, "PONG FLOAT35 A5");
    } else if (!l->bad && !strcmp(l->s, "ID")) {
        snprintf(reply, A5_REPLY_SIZE, "ESP32-P4 rev %u.%02u USB-Serial-JTAG",
                 revision/100, revision%100);
    } else if (send) {
        strcpy(reply, "ERR use PING or ID");
    }
    l->n = 0;
    l->bad = false;
    return send;
}
