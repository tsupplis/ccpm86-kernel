/* Behavioral checks for the portable C logic; this simulates the documented
 * XIOS ABI, not a second implementation of the original command parser. */
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include "win.h"
extern int w_command();
static unsigned char mem[8192];
static int calls;
static int paints;
int RECOLOR(seg,p,a) int seg,p,a; { ++paints; assert((a&255)==mem[p+28]); return 0; }
static int version=0x1431;
int XINIT() { XDATA=1; return 0; }
int FARWORD(seg,p) int seg,p; { return mem[p]|(mem[p+1]<<8); }
int FARBYTE(seg,p) int seg,p; { return mem[p]; }
int FARPUT(seg,p,v) int seg,p,v; { mem[p]=v; mem[p+1]=v>>8; return 0; }
static int disk_calls;
/* A directory entry holds its 12-byte FCB name and its written record count.
 * BDOS MAKE and RENAME both refuse an existing destination. */
struct entry { char name[12]; int records; };
static struct entry files[10];
static int fault, renames, writes;
static char output[512];
static unsigned output_len;

static int lookup(const char *name)
{
    int i;
    for(i=0;i<10;++i)
        if(files[i].name[1] && !memcmp(files[i].name,name,12)) return i;
    return -1;
}

int host_bdos(int fn, intptr_t arg)
{
    char *f=(char *)arg;
    int i;
    if(fn==12) return version;
    if(fn==2 && output_len+1<sizeof(output)) {
        output[output_len++]=(char)arg;
        output[output_len]=0;
    }
    if(fn<15 || fn>23) return 0;
    ++disk_calls;
    i=lookup(f);
    if(fn==22) {
        if(i>=0) return 0x8ff;
        if(fault==22) return 255;
        for(i=0;i<10 && files[i].name[1];++i) ;
        if(i==10) return 255;
        memcpy(files[i].name,f,12);
        files[i].records=0;
        return 0;
    }
    if(i<0) return 255;
    switch(fn) {
    case 17: return 0;
    case 19: files[i].name[1]=0; return 0;
    case 21:
        if(++writes==2 && fault==21) return 2;
        ++files[i].records;
        return 0;
    case 16: return fault==16?255:0;
    case 23:
        if(lookup(f+16)>=0) return 0x8ff;
        ++renames;
        if(renames==fault || (fault==99 && renames>=2)) return 255;
        memcpy(files[i].name,f+16,12);
        return 0;
    default: assert(0); return 255;
    }
}

static void snapshot(int failure, int existing)
{
    char target[12] = {2,'S','A','V','E',' ',' ',' ',' ','T','X','T'};
    int i, preserved=0, extras=0, idx;
    memset(files,0,sizeof(files));
    if(existing) { memcpy(files[0].name,target,12); files[0].records=91; }
    /* A pre-existing working file belongs to its owner. */
    memcpy(files[1].name,target,12);
    memcpy(files[1].name+9,"W$0",3);
    files[1].records=73;
    fault=failure; renames=writes=output_len=0; output[0]=0;
    assert(w_write(1,2,"B:SAVE.TXT")==!failure);
    assert(files[1].records==73 && !memcmp(files[1].name+9,"W$0",3));
    idx=lookup(target);
    for(i=0;i<10;++i) {
        if(i==1 || i==idx || !files[i].name[1]) continue;
        ++extras;
        if(files[i].records==91) ++preserved;
    }
    if(failure==99) {
        assert(idx<0 && preserved==1 && extras==1);
        assert(strstr(output,"B:SAVE.B$0"));
    } else {
        assert(extras==0);
        if(!failure) assert(idx>=0 && files[idx].records==writes && writes>=2);
        else if(existing) assert(idx>=0 && files[idx].records==91);
        else assert(idx<0);
    }
}
int XCALL(fn,b,c,d) int fn,b,c,d;
{
    int p=1024+128*(d&255);
    ++calls;
    if(fn==16) return d==255?512:p;
    if(fn==20) { FARPUT(1,p+2,c); FARPUT(1,p+4,b); }
    if(fn==21) { FARPUT(1,p+14,c); mem[p+30]=d>>8; }
    if(fn==24) FARPUT(1,p+24,c?0xb800:0xb000);
    if(fn==19 && c==3 && d<4) mem[512]=d;
    return 0;
}
static int command(s) char *s;
{
    char t[256]; strcpy(t,s); return w_command(t);
}
int main()
{
    struct window w,before;
    int i,old;
    mem[513]=4;
    for(i=0;i<4;++i) {
        FARPUT(1,1024+128*i+4,0x174f);
        FARPUT(1,1024+128*i+24,0xb800);
        mem[1024+128*i+28]=7;
    }
    version=0x22; assert(!w_init());
    version=0x1430; assert(!w_init());
    version=0x31; assert(!w_init());
    version=0x1431; assert(w_init());
    assert(window_first==0);
    assert(w_read(1,&w) && w.nrows==24 && w.ncols==80);
    assert(command("change n=1 pr=4,pc=5,nr=10,nc=20,vr=2,vc=3,tr=row,d=b&w,fg=red,bg=blue"));
    assert(w_read(1,&w));
    assert(w.prow==4 && w.pcol==5 && w.nrows==10 && w.ncols==20);
    assert(w.vrow==2 && w.vcol==3 && w.tracking==1 && w.display==0);
    assert(w.foreground==4 && w.background==1);
    assert(paints==1);
    before=w; old=calls;
    assert(!command("change n=1 pr=25"));
    assert(w_read(1,&w) && !memcmp(&before,&w,sizeof(w)));
    assert(!command("change n=1 pr=7 ="));
    assert(w_read(1,&w) && !memcmp(&before,&w,sizeof(w)));
    assert(!command("change n=1 unknown=4"));
    assert(!command("change n=1 pr=4junk"));
    assert(!command("top n=5"));
    assert(!command("top"));
    assert(!command("write n=0 file=TEST.TXT"));
    assert(!command("write n=0 type=setup"));
    old=disk_calls;
    assert(!command("write n=1 type=window file=@:TEST.TXT"));
    assert(!command("write n=1 type=window file=Q:TEST.TXT"));
    assert(disk_calls==old);
    assert(command("change n=1 prow=9,pcol=62,nrows=24,ncols=80"));
    assert(w_read(1,&w) && w.nrows==16 && w.ncols==19);
    assert(command("top n=1") && mem[512]==1);
    assert(command("full n=2"));

    snapshot(21,1);       /* disk fills after the first write */
    snapshot(22,1);       /* no directory entry available */
    snapshot(16,1);       /* close fails */
    snapshot(1,1);        /* original cannot be renamed */
    snapshot(2,1);        /* cannot install replacement; restore original */
    snapshot(99,1);       /* rollback also fails; keep and name the backup */
    snapshot(21,0);
    snapshot(0,0);
    snapshot(0,1);

    version=0x1441; assert(w_init());
    assert(window_first==1);
    assert(command("change n=2 pr=4,pc=5,nr=10,nc=20,vr=2,vc=3,tr=row,d=b&w,fg=red,bg=blue"));
    assert(w_read(1,&w) && w.prow==4 && w.nrows==10);
    assert(!command("top n=0"));
    assert(command("top n=2") && mem[512]==1);
    assert(command("full n=3"));
    puts("PASS: parser, ranges, state conversion and XIOS dispatch checks");
    return 0;
}
