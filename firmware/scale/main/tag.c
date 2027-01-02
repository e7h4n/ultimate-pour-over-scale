// SPDX-License-Identifier: Apache-2.0
#include "tag.h"
#include <string.h>

unsigned tag_flavor(const uint8_t *p, size_t size)
{
    // Single short NDEF Text record, language en:
    //   ASCII "F35:01" .. "F35:73" -> 1..73 (73-asset library)
    //   ASCII "F35:R1" .. "F35:RD" -> 101..113 (13 curated multi-layer bean recipes)
    static const uint8_t prefix[]={3,13,0xd1,1,9,'T',2,'e','n','F','3','5',':'};
    if (!p || size!=16 || memcmp(p,prefix,sizeof prefix) || p[15]!=0xfe) return 0;
    if (p[13]=='R') {
        unsigned r=0;
        if (p[14]>='1' && p[14]<='9') r=(unsigned)(p[14]-'0');
        else if (p[14]>='A' && p[14]<='D') r=10u+(unsigned)(p[14]-'A');
        return (r>=1u && r<=13u) ? (TAG_RECIPE_BASE+r) : 0;
    }
    if (p[13]<'0' || p[13]>'9' || p[14]<'0' || p[14]>'9') return 0;
    unsigned n=10*(p[13]-'0')+p[14]-'0';
    return n<=73?n:0;
}

static bool command(nci_send_t tx,nci_receive_t rx,uint8_t *data,const uint8_t *cmd)
{
    return tx(cmd,cmd[2]+3) && rx(data,200) && data[0]==(0x40 | (cmd[0] & 0x0f)) &&
           data[1]==cmd[1] && data[2]>=1 && data[3]==0;
}

unsigned pn7160_read(nci_send_t send,nci_receive_t receive)
{
    // NCI 2.0. Preserve vendor RF tuning. No writes to the tag or NFCC EEPROM.
    static const uint8_t reset[]={0x20,0,1,0}, init[]={0x20,1,2,0,0};
    static const uint8_t map[]={0x21,0,4,1,2,1,1};  // T2T poll, FRAME
    static const uint8_t find[]={0x21,3,3,1,0,1};   // passive NFC-A only
    static const uint8_t read4[]={0,0,2,0x30,4};
    uint8_t r[258];
    if (!command(send,receive,r,reset) || !receive(r,200) || r[0]!=0x60 || r[1]!=0 ||
        !command(send,receive,r,init) || !command(send,receive,r,map) ||
        !command(send,receive,r,find)) return 0;
    // Single activation. Reject multiple-tag discovery, chained data and other protocols.
    if (!receive(r,3000) || r[0]!=0x61 || r[1]!=5 || r[2]<7 ||
        r[4]!=1 || r[5]!=2 || r[6]!=0 || !send(read4,sizeof read4)) return 0;
    if (!receive(r,150)) return 0;
    if (r[0]==0x60 && r[1]==6 && !receive(r,150)) return 0;  // CORE_CONN_CREDITS_NTF
    if (r[0] || r[1] || r[2]!=17 || r[19]!=0) return 0;
    return tag_flavor(&r[3],16);
}
