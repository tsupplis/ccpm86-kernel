/* Isolated CCP/M backend unit test, compiled by Aztec and run as a CMD.
 * INT E0h responses and XIOS media belong to this process. The production
 * backend, far-call gate, 16-bit arithmetic and segmented RAM copies run
 * unchanged. Only the test's snapshot allocation uses real BDOS memory. */
#include <regs.h>
#include <x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "disk.h"

/* Offsets below address the diagnostic's private SYSDAT segment. The DPB
 * describes 2,052 slots: 128 full 512-byte sectors plus four slots in
 * sector 128. Seven sectors per track exercises rollover well before the
 * last DMA buffer starts exactly 64 KiB from the snapshot base. */
enum { PD=0x100, CCB=0x180, DPH=0x200, DPB=0x230, TRACKS=3, SPT=7,
       SECTORS=129, BYTES=512, PARAS=32 };
static byte system_table[1024], buffer[BYTES];
static unsigned sys, ds, base, current, reads, writes, releases, resets;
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
    unsigned *mcb = (unsigned *)arg;
    CHECK(vector == 0xe0 && in->x.ds == ds);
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
    case 12: out->x.ax = 0x1431; break;
    case 154: out->x.es = sys; break;
    case 156: out->x.bx = PD; break;
    case 25: out->x.ax = current; break;
    case 29: break;
    case 14:
        CHECK(!owned);
        if (!arg && scenario == 'D') out->x.ax = 0xffff;
        else current = arg;
        break;
    /* 135 opens MXdisk, 138 takes its token, 139 returns it. A busy
     * queue never grants ownership; a failed release leaves ownership
     * unresolved. Neither condition permits a second release attempt. */
    case 135: CHECK(!memcmp((char *)arg+8,"MXdisk  ",8)); break;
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
    case 55:
        /* Delegate successful allocation to real BDOS so subsequent far
         * reads/writes exercise Aztec pointers on genuine guest memory.
         * M fails before allocation; F injects failure on the matching free. */
        CHECK(owned && mcb[1] == SECTORS*PARAS);
        if (scenario == 'M') { out->x.ax = 0xffff; break; }
        sysint(vector,in,out);
        CHECK(!out->x.ax && mcb[0]);
        base = mcb[0];
        break;
    case 57:
        CHECK((!owned || scenario == 'L') && base && mcb[0] == base);
        if (scenario == 'F') { out->x.ax = 0xffff; break; }
        sysint(vector,in,out);
        CHECK(!out->x.ax);
        base = 0;
        break;
    default: CHECK(0);
    }
    return 0;
}

/* Called through SYSDAT:28h, with the IOPB actually pushed by xios.asm.
 * Reconstruct the linear sector independently, checking both track rollover
 * and the far DMA address at the 64 KiB boundary. */
int service(unsigned sysseg, unsigned uda, unsigned op, unsigned drive_count,
            unsigned track, unsigned sector, unsigned seg, unsigned offset)
{
    unsigned i;
    CHECK(sysseg == sys && uda == sys+1 && owned && current == 1);
    CHECK((peekw(CCB+14,sys) & 8) && (peekw(PD+6,sys) & 2));
    if (op == 9) {
        CHECK(drive_count == 1 && !offset);
        return DPH;
    }
    CHECK(drive_count == 0x101 && track >= TRACKS && sector < SPT);
    i = (track-TRACKS)*SPT+sector;
    if (op == 10) {
        CHECK(i == reads++ && seg == base + i*PARAS && offset == 0);
        if (scenario == 'R' && i == SPT) return 7;
        /* Tag the first byte with the sector index. Reading slot 2048
         * must recover tag 128, rather than wrapping around to tag zero. */
        pokeb(0,seg,i);
        return 0;
    }
    CHECK(op == 11 && i == 128);
    ++writes;
    if (writes == 1) {
        CHECK(seg == ds && offset == (unsigned)buffer);
        return 7; /* production gate must propagate BL back to C */
    }
    CHECK(writes == 2 && seg == base+128*PARAS && !offset);
    CHECK((byte)peekb(0,seg) == 128);
    return 0;
}

int main(int argc, char **argv)
{
    struct SREGS s;
    struct directory dir;
    const char *err, *expected = NULL;
    unsigned state, flags, expected_cleanup = 0;
    int write_attempted;
    CHECK(argc == 2);
    scenario = argv[1][0];
    if (scenario >= 'a' && scenario <= 'z') scenario -= 32;
    segread(&s);
    ds = s.ds;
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
    token = scenario != 'Q';
    state = scenario == 'B' ? 2 : 0;
    flags = 0x40;
    if (scenario == 'K') { state |= 8; flags |= 2; }
    pokew(0x54,sys,CCB);
    pokew(PD+16,sys,sys+1);
    pokew(CCB+14,sys,state);
    pokew(PD+6,sys,flags);
    pokew(0x88,sys,scenario == 'O' ? 4 : 0);
    pokew(DPH+8,sys,DPB);
    pokeb(DPH+6,sys,17);
    pokew(DPB,sys,SPT);
    pokew(DPB+7,sys,2051);
    pokew(DPB+13,sys,TRACKS);
    pokeb(DPB+16,sys,3);

    /* Q/O/B/M/R stop during acquisition. W and K exercise a partial
     * transaction with normal cleanup; K starts with both console/process
     * bits already set. L/D/F fail during cleanup after the I/O path. */
    switch (scenario) {
    case 'Q': expected = "Disk system is busy."; break;
    case 'O': expected = "Some other process has an open file."; break;
    case 'B': expected = "INITDIR must be run in foreground only."; break;
    case 'M': expected = "Insufficient directory workspace."; break;
    case 'R': expected = "Directory read failed."; break;
    case 'L': expected_cleanup = CLOSE_QUEUE; break;
    case 'D': expected_cleanup = CLOSE_RESET | CLOSE_DRIVE; break;
    case 'F': expected_cleanup = CLOSE_MEMORY; break;
    case 'W': case 'K': break;
    default: CHECK(0);
    }
    err = disk_open(1,&dir);
    if (expected) CHECK(err && !strcmp(err,expected));
    else {
        CHECK(!err && reads == SECTORS && dir.sectors == SECTORS);
        slot_read(2048,buffer);
        CHECK(buffer[0] == 128);
        sector_read_saved(128,buffer);
        CHECK(buffer[0] == 128);
        CHECK(sector_write(128,buffer) == 7);
        CHECK(!sector_restore(128));
    }
    /* Verify service effects separately from the reported status. A failed
     * queue release suppresses reset/select but still permits a free. A
     * failed reselect leaves B current; a failed free leaves base recorded.
     * Pre-existing console state must survive all three failures. */
    CHECK(disk_close(&write_attempted) == expected_cleanup);
    CHECK(!!write_attempted == !expected);
    CHECK(owned == (scenario == 'L') && !!base == (scenario == 'F'));
    CHECK(current == (scenario == 'L' || scenario == 'D'));
    CHECK(token == (scenario != 'Q' && scenario != 'L') && releases == token);
    CHECK(peekw(CCB+14,sys) == state && peekw(PD+6,sys) == flags);
    CHECK(reads == (expected ? (scenario == 'R' ? SPT+1 : 0) : SECTORS));
    CHECK(writes == (expected ? 0 : 2) && resets == (!expected && scenario != 'L'));
    CHECK(peekb(DPH+6,sys) == (expected ? 17 : 0));
    printf("BACKEND PASS %c\n",scenario);
    return 0;
}
