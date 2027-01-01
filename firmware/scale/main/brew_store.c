// SPDX-License-Identifier: Apache-2.0
// R4D append-only NOR archive. No directory sector, in-place update or auto-erase.
// Each independent valid header owns one to eight consecutive 32 KiB blocks.
// Erased pages are checked before the first program. A torn write is never
// reused unless it left every byte erased. Flash encryption is not enabled.
#include "brew_store.h"
#include <inttypes.h>
#include <string.h>
#include <stdarg.h>

#define MAGIC 0x31433446u // F4C1, little endian
#define TAIL_OFFSET 96u
static uint32_t crc(uint32_t x,const void *buf,size_t n)
{
    const uint8_t *p=buf;
    x=~x;
    while(n--){
        x^=*p++;
        for(int k=0;k<8;k++) x=(x>>1)^(0xedb88320u & -(x&1u));
    }
    return ~x;
}
static unsigned blocks(uint32_t n)
{
    return (unsigned)((CUP_START+n*sizeof(pair_record)+CUP_BLOCK-1)/CUP_BLOCK);
}
static bool valid(const cup_header *h,unsigned slot)
{
    return h->magic==MAGIC && h->id && h->n<=CUP_MAX_SAMPLES && slot+blocks(h->n)<=CUP_SLOTS &&
        h->kind>=CUP_ABORT && h->kind<=CUP_LIFT && h->interrupt_after<=h->n &&
        h->onset>=0 && h->onset<=INT64_MAX-INT32_MAX &&
        crc(0,h,offsetof(cup_header,header_crc))==h->header_crc;
}
static bool fresh(brew_device *d,size_t base,size_t count)
{
    uint8_t b[256];
    while(count){
        size_t n=count<sizeof b?count:sizeof b;
        if(!d->read(d->ctx,base,b,n)) return false;
        for(size_t i=0;i<n;i++) if(b[i]!=0xff) return false;
        base+=n;
        count-=n;
    }
    return true;
}
bool brew_find_free(brew_device *d,uint32_t id,unsigned *slot)
{
    if(!d || !id) return false;
    *slot=CUP_SLOTS;
    for(unsigned k=0;k<CUP_SLOTS;){
        cup_header h;
        if(!d->read(d->ctx,k*CUP_BLOCK,&h,sizeof h)) return false;
        if(valid(&h,k)){
            if(h.id==id) return false;
            k+=blocks(h.n);
        }else{
            if(h.magic==UINT32_MAX && *slot==CUP_SLOTS && fresh(d,k*CUP_BLOCK,CUP_BLOCK)) *slot=k;
            k++;
        }
    }
    return *slot<CUP_SLOTS;
}
// Stage each write in internal RAM and verify before pasting the commit word.
static bool put(brew_device *d,size_t a,const void *src,size_t n)
{
    uint8_t buf[256],check[256];
    const uint8_t *p=src;
    while(n){
        size_t z=n<sizeof buf?n:sizeof buf;
        memcpy(buf,p,z);
        if(!d->write(d->ctx,a,buf,z) || !d->read(d->ctx,a,check,z) || memcmp(buf,check,z)) return false;
        n-=z; a+=z; p+=z;
    }
    return true;
}
bool brew_save(brew_device *d,unsigned slot,cup_header *h,const pair_record *records)
{
    if(!d || !records || slot>=CUP_SLOTS || h->n>CUP_MAX_SAMPLES) return false;
    const size_t addr=slot*CUP_BLOCK,bytes=h->n*sizeof *records;
    h->magic=MAGIC;
    h->payload_crc=crc(0,records,bytes);
    h->header_crc=crc(0,h,offsetof(cup_header,header_crc));
    if(!valid(h,slot) || !fresh(d,addr,blocks(h->n)*CUP_BLOCK)) return false;
    return put(d,addr+4,(uint8_t *)h+4,sizeof *h-4) &&
        put(d,addr+CUP_START,records,bytes) && put(d,addr,h,4);
}
bool brew_tds(brew_device *d,unsigned slot,cup_tail *t)
{
    cup_header h;
    if(!d || slot>=CUP_SLOTS || !t->tds) return false;
    const size_t a=slot*CUP_BLOCK;
    if(!d->read(d->ctx,a,&h,sizeof h) || !valid(&h,slot) || h.id!=t->id ||
       h.kind==CUP_ABORT || !fresh(d,a+TAIL_OFFSET,sizeof *t)) return false;
    t->crc=crc(0,t,offsetof(cup_tail,crc));
    return put(d,a+TAIL_OFFSET,t,sizeof *t);
}
typedef struct { FILE *out; uint32_t sum,rows; } stream;
static bool line(stream *s,const char *fmt,...)
{
    char buf[210];
    va_list args;
    va_start(args,fmt);
    int n=vsnprintf(buf,sizeof buf,fmt,args);
    va_end(args);
    if(n<0 || (size_t)n>=sizeof buf) return false;
    s->sum=crc(s->sum,buf,(size_t)n);
    ++s->rows;
    return fputs(buf,s->out)>=0;
}
static bool read_cup(brew_device *d,unsigned slot,const cup_header *h,stream *s)
{
    size_t a=slot*CUP_BLOCK;
    cup_tail t;
    if(!d->read(d->ctx,a+TAIL_OFFSET,&t,sizeof t)) return false;
    if(!line(s,"event,us,source,a_cg,server_cg,filter_us,server_us,valid,dose_dg,zero_total_cg,"
               "zero_server_cg,water_cg,out_cg,tds_milli_pct,interrupted,gap\n") ||
       !line(s,"start,%"PRId64",,,,,,,%u,%"PRId32",%"PRId32",,,,,\n",h->onset,h->dose,h->zero[0],h->zero[1])) return false;
    uint32_t sum=0;
    pair_record rows[20];
    for(uint32_t i=0;i<=h->n;++i){
        if(h->interrupted && h->interrupt_after==i &&
           !line(s,"interrupt,%"PRId64",,,,,,,,,,,,,1,%u\n",h->interrupt,h->interrupt_gap)) return false;
        if(i==h->n) break;
        if(i%20==0){
            size_t size=(h->n-i<20?h->n-i:20)*sizeof(pair_record);
            if(!d->read(d->ctx,a+CUP_START+i*sizeof(pair_record),rows,size)) return false;
            sum=crc(sum,rows,size);
        }
        pair_record p=rows[i%20];
        int64_t us=h->onset+(p.dt_gap&0x7fffffff);
        if(!line(s,"sample,%"PRId64",A,%"PRId32",%"PRId32",%"PRId64",%"PRId64",1,,,,,,,,%u\n",
                 us,p.a,p.b,us,us,(unsigned)(p.dt_gap>>31))) return false;
    }
    const char *kind=h->kind==CUP_ABORT?"abort":h->kind==CUP_LIFT?"lift":"manual";
    if(sum!=h->payload_crc || !line(s,"%s,%"PRId64",,,,,,,,,,%"PRId32",%"PRId32",,%u,%u\n",
                kind,h->end,h->water,h->out,h->interrupted,h->gap)) return false;
    if(t.id==h->id && t.tds && t.gap<=1 && crc(0,&t,offsetof(cup_tail,crc))==t.crc)
        return line(s,"tds,%"PRId64",,,,,,,,,,,,%"PRIu32",,%u\n",t.us,t.tds,(unsigned)t.gap);
    return true;
}
static bool archive(brew_device *d,uint32_t id,stream *s)
{
    for(unsigned k=0;k<CUP_SLOTS;){
        cup_header h;
        if(!d->read(d->ctx,k*CUP_BLOCK,&h,sizeof h)) return false;
        if(!valid(&h,k)){k++;continue;}
        if(id && h.id==id) return read_cup(d,k,&h,s);
        if(!id && !line(s,"CUP %08"PRIX32" %"PRIu32" %u\n",h.id,h.n,blocks(h.n))) return false;
        k+=blocks(h.n);
    }
    return !id;
}
bool brew_csv(brew_device *d,uint32_t id,FILE *out)
{
    stream s={.out=out};
    return id && d && archive(d,id,&s);
}
bool brew_command(brew_device *d,const char *cmd,FILE *out)
{
    uint32_t id=0;
    if(strcmp(cmd,"LIST")){
        if(strncmp(cmd,"GET ",4)) return false;
        if(strlen(cmd)!=12 || strspn(cmd+4,"0123456789abcdefABCDEF")!=8 ||
           sscanf(cmd+4,"%8"SCNx32,&id)!=1 || !id){
            fputs("ERR GET eight hexadecimal digits\n",out);return true;
        }
    }
    stream s={.out=out};
    if(!d) fputs("ERR BUSY\n",out);
    else if(archive(d,id,&s)) fprintf(out,"END %08"PRIX32" %"PRIu32" %08"PRIX32"\n",id,s.rows,s.sum);
    else fputs("ERR ARCHIVE\n",out);
    return true;
}
