/* INITDIR d: prepares an already formatted CP/M directory for timestamping.
 * SET selects the stamping policy separately. INITDIR changes directory
 * entries only; the extents still address the same file data blocks.
 *
 * The behavioral reference is Digital Research's INITDIR.PLI. Its history
 * records the reconstruction fix (12 Nov 1982), CCP/M-86 adaptation
 * (24 Jan 1983) and raw password input (2 Feb 1984).
 *
 * A 128-byte logical directory record contains four 32-byte slots. Byte 0
 * identifies a file extent (00h..0Fh, user number), an extended FCB
 * (10h..1Fh, user + 16), a directory label (20h), a timestamp FCB
 * (SFCB, 21h), or a deleted/free slot (E5h). In a stamped record, slot
 * three holds metadata for slots zero, one and two. A physical XIOS sector
 * can contain multiple such records; the four-slot grouping never changes.
 */
#include <stdlib.h>
#include <string.h>
#include "disk.h"

#define EMPTY 0xe5
#define LABEL 0x20
#define STAMP 0x21
#define ENABLE 1
#define CLEAR 2
#define REMOVE 3

static struct directory dir;
static byte original[4096], output[4096];

static int upper(int c)
{
    return c >= 'a' && c <= 'z' ? c-'a'+'A' : c;
}

static int drive_number(int letter)
{
    int c = upper(letter);
    if (c < 'A' || c > 'P') return -1;
    return c-'A';
}

static int ask(const char *msg)
{
    char answer[16];
    say(msg);
    say(" (Y/N)? ");
    if (read_line(answer, sizeof answer, 0) < 0) return -1;
    return upper(*answer) == 'Y';
}

/* The label holds the eight-character password reversed at bytes 16..23.
 * XOR each stored byte with the key at 13 (the password checksum). Thus
 * byte 23 decodes to the first character; space or below means no password
 * by INITDIR convention. Compare uppercase input padded to eight characters with spaces.
 * Authorization happens during preflight, even if the label is at the end.
 */
static int authorized(const byte *label)
{
    char pass[9];
    unsigned i, n;
    if ((label[23] ^ label[13]) <= ' ') return 1;
    say("Directory is password protected.\r\nPassword, please.  >");
    if (read_line(pass, sizeof pass, 1) < 0) return 0;
    n = strlen(pass);
    for (i = 0; i < 8; ++i)
        if ((label[23-i] ^ label[13]) != (i < n ? upper(pass[i]) : ' '))
            return 0;
    return 1;
}

/* first[h] is one plus the earliest XFCB slot with that hash; zero means
 * no candidate. The snapshot retains every XFCB, so a collision costs a
 * longer scan and cannot discard a candidate. PL/I instead saved as many
 * XFCBs as fit and rescanned the directory when the table filled. */
#define BUCKETS 127
static unsigned first[BUCKETS];
static unsigned bucket(const byte *entry)
{
    unsigned h = entry[0] & 15, i;
    for (i = 1; i <= 11; ++i) h = h*33 + entry[i];
    return h % BUCKETS;
}

/* EX at byte 12 and the extent-module bits in S2 at 14 identify the
 * first physical extent (EX <= DPB.EXM, module zero). Match the user and
 * all eleven stored name/type bytes, including their high attribute bits.
 * Each ten-byte SFCB field holds two four-byte stamps, password mode, and
 * one reserved byte. XFCB[24..31] supplies the dates and XFCB[12] the mode.
 * Keep the XFCB itself, including its password and other control bytes. */
static void metadata(byte *stamp, const byte *file)
{
    unsigned i = first[bucket(file)];
    byte x[32];
    if (!i || file[12] > dir.extent_mask || (file[14] & 63)) return;
    for (--i; i < dir.slots; ++i) {
        slot_read(i, x);
        if (x[0] != file[0]+16) continue;
        if (memcmp(file+1, x+1, 11) == 0) {
            memcpy(stamp, x+24, 8);
            stamp[8] = x[12];
            return;
        }
    }
}

/* Replay BUILDNEW/COMPARE against the immutable snapshot. The OEM command
 * visited files backwards and searched the saved XFCBs forwards. A match
 * marked that element used and shortened the searchable prefix by one,
 * even when the matched element was in the middle. Never move an element
 * to fill that hole: doing so loses the historical directory-order effect.
 *
 * The result maps output slots to one-based snapshot slots, so the existing
 * forward writer and its rollback are independent of the lookup policy.
 * Only [LEGACY] needs the tables, and both are allocated before any write. */
static unsigned *legacy_matches;
static int plan_legacy(unsigned count, unsigned last, unsigned live,
                       int compact, int mode)
{
    unsigned *candidates, i, j, n = 0, dest;
    byte file[32], x[32];

    if (!count) return 1;
    if (dir.slots > (unsigned)-1 / sizeof(unsigned)) return 0;
    legacy_matches = calloc(dir.slots, sizeof(unsigned));
    candidates = malloc(count * sizeof(unsigned));
    if (!candidates || !legacy_matches) {
        free(candidates);
        return 0;
    }
    for (i = 0; i < last; ++i) {
        slot_read(i, file);
        if (file[0] >= 16 && file[0] < LABEL) candidates[n++] = i+1;
    }
    for (i = last; i && n; ) {
        slot_read(--i, file);
        if (file[0] == EMPTY || file[0] == STAMP) continue;
        --live;
        if (file[0] >= 16 || file[12] > dir.extent_mask) continue;
        dest = i;
        if (mode == ENABLE) {
            /* Every fourth output slot belongs to the preceding three. */
            if (compact) dest = live;
            dest += dest/3;
        }
        for (j = 0; j < n; ++j) {
            if (!candidates[j]) continue;
            slot_read(candidates[j]-1, x);
            if (x[0] == file[0]+16 && memcmp(x+1,file+1,11) == 0) {
                legacy_matches[dest] = candidates[j];
                candidates[j] = 0;
                --n;
                break;
            }
        }
    }
    free(candidates);
    return 1;
}

static const char *rewrite(int legacy)
{
    unsigned i, used = 0, last = 0, capacity = dir.slots/4*3;
    unsigned src = 0, sector, off, pos, len, h, count = 0, match;
    int mode = ENABLE, compact, answer;
    byte e[32], *p, *stamp;

    /* INITDIR uses the fourth slot of the first record to decide which
     * questions to ask. A later isolated SFCB can be residue from an
     * interrupted conversion. ENABLE reclaims it; CLEAR requires a
     * complete layout so it cannot erase a live entry in a stamp slot. */
    slot_read(3, e);
    if (e[0] == STAMP) {
        say("Directory already re-formatted.\r\n");
        answer = ask("Do you want to recover time/date directory space");
        if (answer < 0) return 0;
        if (answer) mode = REMOVE;
        else {
            if (ask("Do you want the existing time stamps cleared") != 1) return 0;
            mode = CLEAR;
        }
    }

    for (i = 0; i < dir.slots; ++i) {
        slot_read(i, e);
        if (mode == CLEAR && ((i & 3) == 3) != (e[0] == STAMP))
            return "Incomplete timestamp directory.";
        if (e[0] == EMPTY || e[0] == STAMP) continue;
        if (e[0] > LABEL) return "Unrecognized directory entry.";
        if (e[0] == LABEL && !authorized(e)) return "Wrong password.";
        if (e[0] >= 16 && e[0] < LABEL) {
            ++count;
            h = bucket(e);
            if (!first[h]) first[h] = i+1;
        }
        ++used;
        last = i+1;
    }
    if (mode == ENABLE && used > capacity) return "Not enough room in directory.";
    /* 'last' is one past the last live input slot. Keep interior holes if
     * that whole prefix fits into three slots per record. Otherwise pack
     * the live entries in their original order. 'used' includes the label
     * and XFCBs, so exactly capacity live entries is a valid conversion. */
    compact = last > capacity;
    if (legacy && mode != REMOVE && !plan_legacy(count,last,used,compact,mode))
        return "Insufficient directory workspace.";

    /* The original expanded backwards on disk and collapsed holes with two
     * alternating buffers when necessary. Here src walks a saved directory,
     * so a forward write cannot destroy unread input. Start with the full
     * saved physical sector to preserve any bytes beyond the final slot. */
    for (sector = 0; sector < dir.sectors; ++sector) {
        sector_read_saved(sector, original);
        memcpy(output, original, dir.sector_bytes);
        len = dir.slots - sector*(dir.sector_bytes/32);
        if (len > dir.sector_bytes/32) len = dir.sector_bytes/32;
        for (off = 0; off < len; ++off) {
            p = output+32*off;
            if (mode == REMOVE) {
                /* STRIP changes only the SFCB status and label mode. Keep
                 * label bits 7 and 0, as in the original's 81h mask. */
                if (*p == STAMP) *p = EMPTY;
                if (*p == LABEL) p[12] &= 0x81;
            } else if (mode == CLEAR) {
                if ((off & 3) == 3) {
                    memset(p+1, 0, 31);
                }
            } else {
                memset(p, 0, 32);
                if ((off & 3) == 3) { *p = STAMP; continue; }
                *p = EMPTY;
                while (src < last) {
                    slot_read(src++, e);
                    if (e[0] == STAMP) e[0] = EMPTY;
                    if (compact && e[0] == EMPTY) continue;
                    memcpy(p, e, 32);
                    break;
                }
            }
        }
        /* Resolve associations after placing the new slots. Their position
         * in the output record determines which of the three SFCB fields
         * belongs to each file. CLEAR also restores XFCB-derived values. */
        if (mode != REMOVE) {
            for (off = 0; off < len; ++off) {
                p = output+32*off;
                pos = off & 3;
                if (pos == 3 || *p >= 16) continue;
                stamp = output+(off-pos+3)*32+1+pos*10;
                if (legacy_matches) {
                    match = legacy_matches[sector*(dir.sector_bytes/32)+off];
                    if (match) {
                        slot_read(match-1, e);
                        memcpy(stamp,e+24,8);
                        stamp[8] = e[12];
                    }
                } else metadata(stamp, p);
            }
        }
        if (memcmp(original, output, dir.sector_bytes) &&
            sector_write(sector, output)) {
            int failed = 0;
            /* A failed write may have transferred part of this sector.
             * Restore the entire attempted prefix from the saved sectors;
             * keep going if one restore fails. Recovery requires the process
             * and RAM snapshot to survive. Power loss can leave mixed media. */
            do {
                if (sector_restore(sector)) failed = 1;
            } while (sector--);
            return failed ? "Write and directory restoration failed." :
                            "Write failed. Original directory restored.";
        }
    }
    return 0;
}

static int option_is(const char *arg, const char *name)
{
    while (*arg && upper(*arg) == *name) { ++arg; ++name; }
    /* CCP/M command options may omit the final closing bracket. */
    return !*arg && (!*name || (*name == ']' && !name[1]));
}

static void legacy_info(void)
{
    say("[LEGACY] reproduces the original INITDIR handling of protected files.\r\n");
    say("When adding or clearing stamps, a protected file can show blank dates\r\n");
    say("and appear unprotected, depending on the order of directory entries.\r\n");
    say("CCP/M may later discard that file's password record.\r\n");
}

/* The command line selects a drive with a colon. At the recovery prompt
 * the original accepts just a letter. Confirm before acquiring any disk
 * resources, and close after every open attempt, including partial opens. */
int main(int argc, char **argv)
{
    char line[16], letter[2];
    int drive = argc > 1 && argv[1][0] && argv[1][1] == ':'
                ? drive_number(argv[1][0]) : -1;
    const char *error, *option = NULL;
    int legacy = 0, write_attempted;
    unsigned cleanup;
    if (drive >= 0 && argv[1][2] && argv[1][2] != '[') goto usage;
    if (drive >= 0 && argv[1][2] == '[') option = argv[1]+2;
    else if (argc > 1 && argv[1][0] == '[') option = argv[1];
    if (argc > 2) {
        if (argc != 3 || option || argv[2][0] != '[') goto usage;
        option = argv[2];
    }
    if (option) {
        if (option_is(option,"[HELP]")) {
            say("Usage: INITDIR d: {[LEGACY]}\r\n");
            say("Normally INITDIR keeps both dates and the protection mode for each match.\r\n");
            legacy_info();
            say("Use it when you need the historical directory result.\r\n");
            say("Example: INITDIR B: [LEGACY]  (the closing bracket is optional).\r\n");
            return 0;
        }
        if (!option_is(option,"[LEGACY]")) goto usage;
        legacy = 1;
        legacy_info();
    }
    while (drive < 0) {
        say("ERROR: Unrecognized drive.\r\nEnter Drive: ");
        if (read_line(line, sizeof line, 0) <= 0) return 0;
        drive = drive_number(line[0]);
    }
    letter[0] = 'A'+drive;
    letter[1] = 0;
    say("INITDIR WILL ACTIVATE TIME STAMPS FOR SPECIFIED DRIVE.\r\n");
    say("Do you want to re-format the directory on drive: ");
    if (ask(letter) != 1) return 0;
    error = disk_open(drive, &dir);
    if (!error) error = rewrite(legacy);
    if (legacy_matches) free(legacy_matches);
    cleanup = disk_close(&write_attempted);
    if (error) {
        say("ERROR: ");
        say(error);
        say("\r\n");
    }
    if (cleanup) {
        if (!error && write_attempted) say("Directory written.\r\n");
        if (cleanup & CLOSE_QUEUE) say("Cleanup failed: cannot release disk queue.\r\n");
        if (cleanup & CLOSE_RESET) say("Cleanup failed: cannot reset disk system.\r\n");
        if (cleanup & CLOSE_DRIVE) say("Cleanup failed: cannot restore original drive.\r\n");
        if (cleanup & CLOSE_MEMORY) say("Cleanup failed: cannot release snapshot memory.\r\n");
    }
    if (error || cleanup) say("INITDIR TERMINATED.\r\n");
    return error != 0 || cleanup != 0;
usage:
    say("Usage: INITDIR d: {[LEGACY]}  or  INITDIR [HELP]\r\n");
    return 1;
}
