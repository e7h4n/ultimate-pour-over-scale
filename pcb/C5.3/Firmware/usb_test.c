// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include "a5_console.h"
static a5_line p;
static char reply[A5_REPLY_SIZE];
static void test(const char *s, const char *expected) {
    for (; *s; s++) assert(!a5_rx(&p, *s, 301, reply));
    assert(a5_rx(&p, '\n', 301, reply) == !!expected);
    if (expected) assert(!strcmp(reply, expected));
}
int main(void) {
    test("", NULL);
    test("PING", "PONG FLOAT35 A5");
    test("ID\r", "ESP32-P4 rev 3.01 USB-Serial-JTAG");
    test("ERASE", "ERR use PING or ID");
    test("PING\x01", "ERR use PING or ID");
    test("0123456789012345678901234567890123456789PING", "ERR use PING or ID");
    test("PING", "PONG FLOAT35 A5");
    puts("USB application parser: PING, ID, empty line, CRLF, invalid commands, oversize and recovery passed. Host only.");
}
