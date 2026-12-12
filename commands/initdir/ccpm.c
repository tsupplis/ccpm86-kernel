/* CCP/M-86 3.1 disk and console backend for Aztec small-model C.
 * BDOS handles login, memory and queue ownership; XIOS transfers physical
 * sectors under the disk mutex. System pointers below are offsets in
 * SYSDAT, except UDA, which is a segment. C buffers are near offsets in DS.
 * The layout follows the CCP/M-86 INITDIRA interface to this kernel.
 */
#include <regs.h>
#include <x86.h>
#include <string.h>
#include "disk.h"

extern unsigned xselect(unsigned sys, unsigned uda, unsigned drive);
extern int xsector(unsigned sys, unsigned uda, unsigned op, unsigned drive,
                   unsigned track, unsigned sector, unsigned seg, unsigned addr);

static unsigned ds, sys, uda, pd, ccb, header, drive, old_drive;
static unsigned spt, tracks, bytes;
static unsigned old_keep, old_switch;
static int selected, locked, foreground, wrote;
static struct { unsigned base, paras; byte ext; } memory;
static struct { unsigned reserved, id, count, buffer; char name[8]; } queue;
static union REGS regs;

/* BDOS uses INT E0h, CX=function, DX=word or near pointer. AX carries
 * ordinary status; S_SYSDAT and P_PDADR also supply segment/pointer
 * results in ES and BX. Consume those registers before the next call. */
static unsigned call(unsigned function, unsigned arg)
{
    struct SREGS s;
    segread(&s);
    regs.x.ds = s.ds;
    regs.x.es = s.es;
    regs.x.cx = function;
    regs.x.dx = arg;
    sysint(0xe0, &regs, &regs);
    return regs.x.ax;
}

void say(const char *s)
{
    while (*s) call(2, *s++);
}

/* Direct console I/O (6, FFh) returns zero when no character is pending.
 * Handle editing locally so password bytes never echo: ^H/DEL erase one,
 * ^X erases the line, ^C returns cancellation to the owner of the locks.
 * A full secret field rings BEL for each extra printable key. Editing
 * remains available until Enter.
 * BDOS 11 restores console status handling after raw input, as in DIOMOD.
 * This reader terminates on CR even for an eight-character password; the
 * PL/I password loop also terminates as soon as its eighth byte is read. */
int read_line(char *s, int cap, int secret)
{
    int n = 0, c;
    for (;;) {
        c = call(6, 0xff) & 255;
        if (!c) continue;
        if (c == 3) { n = -1; break; }
        if (c == 13) break;
        if (c == 8 || c == 24 || c == 127) {
            do {
                if (!n) break;
                --n;
                if (!secret) say("\b \b");
            } while (c == 24);
        } else if (c >= 32 && n < cap-1) {
            s[n++] = c;
            if (!secret) call(2, c);
        } else if (secret && c >= 32) {
            call(2, 7); /* BEL */
        }
    }
    call(11, 0);
    say("\r\n");
    s[n < 0 ? 0 : n] = 0;
    return n;
}

/* Address the snapshot in 16-byte paragraphs. Each physical sector starts
 * at offset zero in its own segment view, so a transfer cannot wrap a
 * 16-bit DMA offset even when the full directory exceeds 64 KiB. */
static unsigned saved(unsigned sector)
{
    return memory.base + sector * (bytes / 16);
}

/* sector is relative to the directory. OFF skips the reserved tracks;
 * SPT gives the divisor used by the CCP/M XIOS interface. INITDIRA's
 * SECTRN returns the sector unchanged on this target. */
static int io(unsigned op, unsigned sector, unsigned seg, unsigned offset)
{
    return xsector(sys, uda, op, drive, tracks + sector/spt, sector%spt,
                   seg, offset);
}

const char *disk_open(unsigned target, struct directory *d)
{
    unsigned dpb, mask, i, state, flag, version, slots_per_sector;
    struct SREGS s;
    segread(&s);
    ds = s.ds;
    version = call(12, 0);
    if ((version & 0xfdff) != 0x1431) return "Requires Concurrent CP/M-86 3.1.";
    /* S_SYSDAT (154) returns the system segment. P_PDADR (156) locates
     * our process descriptor: +10h is UDA segment, +20h console number.
     * SYSDAT:54h points to the array of 2Ch-byte console control blocks. */
    call(154, 0);
    sys = regs.x.es;
    call(156, 0);
    pd = regs.x.bx;
    uda = peekw(pd+16, sys);
    ccb = peekw(0x54, sys) + 0x2c * (byte)peekb(pd+32, sys);
    drive = target;
    old_drive = call(25, 0);
    if (call(29, 0) & (1U << drive)) return "Disk is READ ONLY.";
    if (call(14, drive)) return "Cannot select drive.";
    selected = 1;
    /* BDOS select above synchronizes its login with XIOS. Open the named
     * mutex queue (135); older systems use the lower-case name. Conditional
     * read (138) takes the token without blocking. Check the system-wide
     * open-drive vector at 88h while holding it, before bypassing BDOS. */
    memcpy(queue.name, "MXdisk  ", 8);
    if (call(135, (unsigned)&queue)) {
        memcpy(queue.name, "mxdisk  ", 8);
        if (call(135, (unsigned)&queue)) return "Cannot open disk queue.";
    }
    if (call(138, (unsigned)&queue)) return "Disk system is busy.";
    locked = 1;
    if (peekw(0x88, sys)) return "Some other process has an open file.";
    /* CCB state +0Eh: bit 1 means background, bit 3 inhibits switching.
     * PD flags +06h: KEEP is bit 1. Remember bits owned by the caller so
     * cleanup only undoes our changes. INITDIRA also boosted priority for
     * speed; the C command keeps the process at its current priority. */
    state = peekw(ccb+14, sys);
    if (state & 2) return "INITDIR must be run in foreground only.";
    old_switch = state & 8;
    pokew(ccb+14, sys, state | 8);
    flag = peekw(pd+6, sys);
    old_keep = flag & 2;
    pokew(pd+6, sys, flag | 2);
    foreground = 1;
    header = xselect(sys, uda, drive);
    if (!header) return "Cannot select drive.";
    /* SELDSK returns a DPH offset, zero on failure. DPH+8 holds the
     * DPB offset. Its leading FFFFh identifies a DOS extended DPB; a DOS
     * root directory cannot contain CP/M SFCBs. For a CP/M DPB, EXM (+4)
     * is the extent mask, DRM (+7) the last slot, OFF (+13) the reserved
     * track count, and PHM (+16) the physical record mask. PHM+1 counts
     * 128-byte records per physical sector; the two C buffers hold 4 KiB. */
    dpb = peekw(header+8, sys);
    spt = peekw(dpb, sys);
    if (spt == 0xffff) return "Requires CP/M media.";
    mask = (byte)peekb(dpb+16, sys);
    if (!spt || mask > 31 || (mask & (mask+1))) return "Invalid disk geometry.";
    bytes = (mask+1)*128;
    tracks = peekw(dpb+13, sys);
    d->extent_mask = (byte)peekb(dpb+4, sys);
    d->slots = (unsigned)peekw(dpb+7, sys) + 1;
    slots_per_sector = bytes/32;
    if (!d->slots || (d->slots & 3)) return "Invalid directory size.";
    d->sectors = (d->slots-1)/slots_per_sector + 1;
    d->sector_bytes = bytes;
    if ((unsigned long)d->sectors * (bytes/16) > 65535UL)
        return "Directory too large to snapshot.";
    /* BDOS 55 fills the memory control block with a segment for exactly
     * the requested paragraphs. Save complete sectors, including the tail
     * of a partly occupied final sector. Insufficient contiguous RAM or
     * any read failure aborts before the first directory write. */
    memory.paras = d->sectors * (bytes/16);
    if (call(55, (unsigned)&memory)) return "Insufficient directory workspace.";
    for (i = 0; i < d->sectors; ++i)
        if (io(10, i, saved(i), 0)) return "Directory read failed.";
    return 0;
}

void slot_read(unsigned i, byte *entry)
{
    movblock(0, memory.base + i*2, (unsigned)entry, ds, 32);
}

void sector_read_saved(unsigned i, byte *data)
{
    movblock(0, saved(i), (unsigned)data, ds, bytes);
}

int sector_write(unsigned i, byte *data)
{
    wrote = 1;
    return io(11, i, ds, (unsigned)data);
}

int sector_restore(unsigned i)
{
    return io(11, i, saved(i), 0);
}

/* Raw writes bypass directory buffers and hash tables. Clear DPH+6 (login
 * sequence) so even permanent media are logged in again on reset. Return
 * the queue token before BDOS reset/select, which need disk services.
 * 'wrote' includes a failed write or a restored directory: cached state
 * must still be refreshed. BDOS 57 frees the exact saved allocation. */
unsigned disk_close(int *write_attempted)
{
    unsigned status = 0;
    *write_attempted = wrote;
    if (wrote) pokeb(header+6, sys, 0); /* force relogin after raw writes */
    if (locked && call(139, (unsigned)&queue)) {
        /* Cannot confirm the token is available. Reset and select can
         * block waiting for it. Console and memory cleanup are independent. */
        status |= CLOSE_QUEUE;
    } else {
        if (wrote && call(13, 0)) status |= CLOSE_RESET;
        if (selected && call(14, old_drive)) status |= CLOSE_DRIVE;
    }
    if (foreground) {
        if (!old_keep) pokew(pd+6, sys, peekw(pd+6, sys) & ~2);
        if (!old_switch) pokew(ccb+14, sys, peekw(ccb+14, sys) & ~8);
    }
    if (memory.base && call(57, (unsigned)&memory)) status |= CLOSE_MEMORY;
    return status;
}
