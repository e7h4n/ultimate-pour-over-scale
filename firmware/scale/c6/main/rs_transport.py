"""Build the RS-only variant of coffee-watch's shared NimBLE client.

The upstream protocol and device configuration stay in the pinned checkout.
Only the build directory receives the generated translation unit.
"""
from hashlib import sha256
from pathlib import Path
import sys


def rs_transport(source):
    # The edits below belong to coffee-watch b8a706a only.
    if sha256(source.encode()).hexdigest() != "655f846467d492377cc58bcaadfc36c9810a14b203cab6e78c0d83404f3f3989":
        raise ValueError("Expected coffee-watch b8a706a firmware/demo/main/transport.c")

    def omit(start, end):
        nonlocal source
        first = source.index(start)
        source = source[:first] + source[source.index(end, first):]

    # Keep one peer, its GATT descriptors and its notification handler.
    omit('// 0: Timemore', 'enum {')
    omit('// The verified DiFluid', 'static const ble_addr_t')
    omit('            if(kind(p)==SCALE)', '                if(!(chr->properties')
    omit('            }\n            p->notify=', '            p->notify=')
    omit('// One scan serves', 'static int scan_target')
    omit('    if((wanted>>SCALE', '    return -1;')
    omit('static void log_hex', 'static int gap(')
    omit('            if(p==&peers[SCALE]', '\n')
    omit('        else {\n            demo_event_t event={.kind=DE_SCALE', '        break;')
    omit('if(c.op==0)', 'if(c.op==1)')
    omit('void transport_find_scale(', 'void transport_find_rs(')
    for fragment in (
        '#include "timemore_bm2.h"\n', 'static ble_addr_t scale_address;\n',
        'SCALE,', 'requested_scale_restart,', ',rx_logged,bad_logged',
        '{DE_SCALE_DOWN,DE_SCALE_UP},', '"Black Mirror 2",',
        'TIMEMORE_BM2_WEIGHT,', 'TIMEMORE_BM2_SERVICE,',
        'which==SCALE?&scale_address:', 'transport_find_scale();',
    ):
        source = source.replace(fragment, '')
    if any(term in source.lower() for term in ('scale', 'timemore', 'bm2')):
        raise ValueError("Unexpected extra BLE peer in the RS client")
    return source


if __name__ == "__main__":
    upstream, output = map(Path, sys.argv[1:])
    output.write_text(rs_transport(upstream.read_text()))
