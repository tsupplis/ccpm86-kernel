/* Isolated CCP/M backend unit test, compiled by Aztec and run as a CMD.
 * INT E0h responses and XIOS media belong to this process. The production
 * backend, far-call gate, 16-bit arithmetic and near-buffer sector I/O run
 * unchanged. Unexpected BDOS services, including allocation, fail the test. */
#include <regs.h>
#include <x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "disk.h"

/* Offsets below address the diagnostic's private SYSDAT segment. The DPB
 * describes 2,052 slots: 128 full 512-byte sectors plus four slots in
 * sector 128. Seven sectors per track exercises rollover well before the
 * last sector starts exactly 64 KiB into the directory. */
enum { PD=0x100, CCB=0x180, DPH=0x200, DPB=0x230, TRACKS=3, SPT=7,
       SECTORS=129, BYTES=512 };
static byte system_table[1024], buffer[BYTES];
static unsigned sys, ds, current, reads, writes, releases, resets;
static unsigned dma_seg, dma_off, searches;
static unsigned version = 0x1431;
static int token, owned, scenario;
/* Two overflow keys, then edit the eighth character and submit. */
static const char keys[] = "12345678xy\b9\r";
static unsigned consumed, emitted;
extern void install(unsigned segment);

static void require(int ok, int line)
{
    if (!ok) {
        printf("BACKEND FAIL %c line %d\n", scenario, line);
        exit(1);
    }
}
#define CHECK(x) require((x) != 0, __LINE__)

/* Diagnostic substitute for ccpm.c's sysint call. Reject invalid service
 * sequences, particularly releasing an unowned token or resetting while
 * the disk mutex is held. */
int testint(int vector, union REGS *in, union REGS *out)
{
    unsigned fn = in->x.cx, arg = in->x.dx;
    CHECK(vector == 0xe0 && in->x.ds == ds);
    if (scenario == 'U') CHECK(fn == 12); /* Reject before touching system tables. */
    out->x.ax = 0;
    switch (fn) {
    case 6:
        CHECK(scenario == 'P' && arg == 0xff && consumed < sizeof keys-1);
        out->x.ax = keys[consumed++];
        break;
    case 2:
        /* Two BELs must coincide with the two rejected keys. CR/LF may
         * appear only after submission; any echoed password byte fails. */
        CHECK(scenario == 'P' && emitted < 4);
        CHECK(arg == (unsigned)"\007\007\r\n"[emitted]);
        CHECK(consumed == (emitted < 2 ? 9+emitted : sizeof keys-1));
        ++emitted;
        break;
    case 11: CHECK(scenario == 'P' && consumed == sizeof keys-1); break;
    case 12: out->x.ax = version; break;
    case 154: out->x.es = sys; break;
    case 156: out->x.bx = PD; break;
    case 25: out->x.ax = current; break;
    case 29:
        /* Drive A is protected throughout. In V a second process also
         * protects our target B between the initial check and lock grant. */
        out->x.ax = scenario == 'V' && owned ? 3 : 1;
        break;
    case 14:
        CHECK(!owned);
        if (!arg && scenario == 'D') out->x.ax = 0xffff;
        else current = arg;
        break;
    case 52: out->x.es = dma_seg; out->x.bx = out->x.ax = dma_off; break;
    case 51: dma_seg = arg; break;
    case 26: dma_off = arg; break;
    case 17:
        /* Raw Search First uses the selected drive and a private record.
         * Exercise both halves of the marker independently on CP/M. */
        CHECK(!owned && current == 1 && dma_seg == ds && dma_off != 0x80);
        CHECK(!memcmp((char *)arg,"????????????",12));
        ++searches;
        if (scenario == 'E') out->x.ax = 0x04ff; /* BDOS select error */
        else if (scenario == 'M') out->x.ax = 0x00ff; /* no entry */
        else {
            ((byte *)dma_off)[0] = scenario == 'W' ? 0 : 0x20;
            ((byte *)dma_off)[15] = scenario == 'T' || scenario == 'W' ? 0x80 : 0;
        }
        break;
    /* 135 opens MXdisk, 138 takes its token, 139 returns it. A busy
     * queue never grants ownership; a failed release leaves ownership
     * unresolved. Neither condition permits a second release attempt. */
    case 135:
        CHECK(scenario != 'T' && scenario != 'E');
        CHECK(!memcmp((char *)arg+8,"MXdisk  ",8));
        break;
    case 138:
        if (!token) out->x.ax = 0xffff;
        else { owned = 1; token = 0; }
        break;
    case 139:
        CHECK(owned);
        if (scenario == 'L') out->x.ax = 0xffff;
        else { owned = 0; token = 1; ++releases; }
        break;
    case 13:
        CHECK(!owned && peekb(DPH+6,sys) == 0);
        ++resets;
        if (scenario == 'D') out->x.ax = 0xffff;
        break;
    default: CHECK(0);
    }
    return 0;
}

/* Called through SYSDAT:28h, with the IOPB actually pushed by xios.asm.
 * Reconstruct the linear sector independently, checking both track rollover
 * and direct sector reads through the 64 KiB directory boundary. */
int service(unsigned sysseg, unsigned uda, unsigned op, unsigned drive_count,
            unsigned track, unsigned sector, unsigned seg, unsigned offset)
{
    unsigned i;
    CHECK(sysseg == sys && uda == sys+1 && owned && current == 1);
    CHECK((peekw(CCB+14,sys) & 8) && (peekw(PD+6,sys) & 2));
    if (op == 9) {
        CHECK(scenario != 'V');
        CHECK(drive_count == 1 && !offset);
        return DPH;
    }
    CHECK((byte)peekb(0x10,uda) >= 0xfe); /* XIOS returns physical errors directly */
    CHECK(drive_count == 0x101 && track >= TRACKS && sector < SPT);
    i = (track-TRACKS)*SPT+sector;
    CHECK(seg == ds && offset == (unsigned)buffer);
    if (op == 10) {
        CHECK(i == reads++);
        if (scenario == 'R' && i == SPT) return 7;
        pokeb(offset,seg,i);
        return 0;
    }
    CHECK(op == 11 && i == 128 && buffer[0] == 128);
    ++writes;
    return 7; /* production gate must propagate BL back to C */
}

int main(int argc, char **argv)
{
    struct SREGS s;
    struct directory dir;
    const char *err, *expected = NULL;
    unsigned i, state, flags, expected_cleanup = 0;
    byte error_mode;
    int write_attempted;
    CHECK(argc == 2);
    scenario = argv[1][0];
    if (scenario >= 'a' && scenario <= 'z') scenario -= 32;
    segread(&s);
    ds = s.ds;
    if (scenario == 'U') {
        static const unsigned unsupported[] = {0x1430, 0x1630, 0x0031, 0x1541, 0x2462};
        for (i = 0; i < sizeof unsupported / sizeof unsupported[0]; ++i) {
            version = unsupported[i];
            err = disk_open(1,&dir);
            CHECK(err && !strcmp(err,"Requires Concurrent BDOS 3.1 or later."));
            CHECK(!disk_close(&write_attempted) && !write_attempted);
        }
        puts("BACKEND PASS U");
        return 0;
    }
    if (scenario == 'P') {
        char input[9];
        CHECK(read_line(input,sizeof input,1) == 8);
        CHECK(!strcmp(input,"12345679") && emitted == 4);
        puts("BACKEND PASS P");
        return 0;
    }
    /* Align the private table to a paragraph so the XIOS vector can use
     * segment:offset addressing. Give the login sequence a nonzero sentinel
     * and seed unrelated PD flags to detect overly broad cleanup. */
    sys = ds + (((unsigned)system_table + 15)/16);
    install(sys);
    dma_seg = ds+1; /* caller's DMA is deliberately outside DS */
    dma_off = 0x80;
    token = scenario != 'Q';
    state = scenario == 'B' ? 2 : 0;
    flags = 0x40;
    if (scenario == 'K') { state |= 8; flags |= 2; }
    pokew(0x54,sys,CCB);
    pokew(PD+16,sys,sys+1);
    error_mode = scenario == 'K' ? 0xff : 0;
    pokeb(0x10,sys+1,error_mode);
    pokew(CCB+14,sys,state);
    pokew(PD+6,sys,flags);
    pokew(0x88,sys,scenario == 'O' ? 4 : 0);
    pokew(DPH+8,sys,DPB);
    pokeb(DPH+6,sys,17);
    pokew(DPB,sys,scenario == 'X' ? 0xffff : SPT);
    pokew(DPB+7,sys,2051);
    pokew(DPB+13,sys,TRACKS);
    pokeb(DPB+16,sys,3);

    switch (scenario) {
    case 'T': case 'X':
        version = 0x1441;
        expected = "Requires CP/M media.";
        break;
    case 'E': expected = "Directory read failed."; break;
    case 'Q': expected = "Disk system is busy."; break;
    case 'V': expected = "Disk is READ ONLY."; break;
    case 'O': expected = "Some other process has an open file."; break;
    case 'B': expected = "INITDIR must be run in foreground only."; break;
    case 'L': expected_cleanup = CLOSE_QUEUE; break;
    case 'D': expected_cleanup = CLOSE_RESET | CLOSE_DRIVE; break;
    case 'M': version = 0x1641; break; /* Concurrent with networking */
    case 'K': version = 0x1462; break;
    case 'W': case 'R': break;
    default: CHECK(0);
    }
    err = disk_open(1,&dir);
    CHECK(searches == 1 && dma_seg == ds+1 && dma_off == 0x80);
    if (expected) CHECK(err && !strcmp(err,expected));
    else {
        CHECK(!err && !reads && dir.sectors == SECTORS);
        for (i = 0; i < SECTORS; ++i) {
            int status = sector_read(i,buffer);
            CHECK((byte)peekb(0x10,sys+1) == error_mode);
            if (scenario == 'R' && i == SPT) { CHECK(status == 7); break; }
            CHECK(!status && buffer[0] == (byte)i);
        }
        if (scenario != 'R') {
            CHECK(sector_write(128,buffer) == 7);
            CHECK((byte)peekb(0x10,sys+1) == error_mode);
        }
    }
    /* A failed queue release suppresses reset/select. The disk must
     * be relogged after any attempted write, including a partial one. */
    CHECK(disk_close(&write_attempted) == expected_cleanup);
    CHECK(!!write_attempted == (!expected && scenario != 'R'));
    CHECK(owned == (scenario == 'L'));
    CHECK(current == (scenario == 'L' || scenario == 'D'));
    CHECK(token == (scenario != 'Q' && scenario != 'L'));
    CHECK(releases == (token && scenario != 'T' && scenario != 'E'));
    CHECK(peekw(CCB+14,sys) == state && peekw(PD+6,sys) == flags);
    CHECK(reads == (expected ? 0 : (scenario == 'R' ? SPT+1 : SECTORS)));
    CHECK(writes == !!write_attempted && resets == (write_attempted && scenario != 'L'));
    CHECK(peekb(DPH+6,sys) == (write_attempted ? 0 : 17));
    printf("BACKEND PASS %c\n",scenario);
    return 0;
}
