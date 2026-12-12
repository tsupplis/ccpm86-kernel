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
#include <string.h>
#include "disk.h"

#define EMPTY 0xe5
#define LABEL 0x20
#define STAMP 0x21
#define ENABLE 1
#define CLEAR 2
#define REMOVE 3

static struct directory dir;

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

/* Each buffer holds one physical sector (up to 4 KiB). Input may be read
 * ahead or behind the sector being edited. Invalidate it on a write to
 * the same sector so subsequent passes see the new directory layout. */
static byte input[4096], output[4096];
static unsigned per_sector, cached_sector = (unsigned)-1;
static const char read_error[] = "Directory read failed.";
static const char write_error[] = "Directory write failed.";

static byte *slot(unsigned i)
{
    unsigned sector = i / per_sector;
    if (sector != cached_sector) {
        if (sector_read(sector, input)) return NULL;
        cached_sector = sector;
    }
    return input + 32*(i % per_sector);
}

static const char *write_output(unsigned sector)
{
    if (sector == cached_sector) cached_sector = (unsigned)-1;
    return sector_write(sector, output) ? write_error : NULL;
}

static unsigned sector_slots(unsigned sector)
{
    unsigned left = dir.slots - sector*per_sector;
    return left < per_sector ? left : per_sector;
}

static int live(const byte *e)
{
    return *e != EMPTY && *e != STAMP;
}

/* Compact towards slot zero before expanding if the last live entry
 * would otherwise fall off the end. Each destination is at or below
 * its source. Stop after the last live entry; expansion ignores the tail. */
static const char *compact(unsigned count)
{
    unsigned src = 0, dest = 0, sector, off;
    const char *error;
    byte *p, *e;
    int changed;
    for (sector = 0; dest < count; ++sector) {
        if (sector_read(sector, output)) return read_error;
        changed = 0;
        for (off = 0; off < per_sector && dest < count; ++off, ++dest) {
            do {
                if (src == dir.slots) return "Directory changed during conversion.";
                e = slot(src++);
                if (!e) return read_error;
            } while (!live(e));
            p = output + 32*off;
            if (memcmp(p,e,32)) {
                memcpy(p,e,32);
                changed = 1;
            }
        }
        if (changed) {
            error = write_output(sector);
            if (error) return error;
        }
    }
    return NULL;
}

/* Keep the first 32 XFCBs in directory order. Further records remain on
 * disk; their relative order survives compaction and expansion. One flag
 * per hash bucket lets ordinary files bypass an unnecessary disk search.
 * A collision costs a scan; identity always includes user and all eleven
 * name/type bytes, including their attribute bits. */
#define SAVED_XFCBS 32
#define BUCKETS 127
static byte passwords[SAVED_XFCBS][32], consumed[SAVED_XFCBS];
static byte overflow[BUCKETS], matched_overflow[BUCKETS];
static unsigned xc_count, remaining, overflow_start;

static unsigned bucket(const byte *e)
{
    unsigned h = e[0] & 15, i;
    for (i = 1; i < 12; ++i) h = h*33 + e[i];
    return h % BUCKETS;
}

static int matches(const byte *x, const byte *file)
{
    return x[0] == file[0]+16 && memcmp(x+1,file+1,11) == 0;
}

static void copy_metadata(byte *field, const byte *x)
{
    /* XFCB offsets 24..31 hold the two dates; byte 12 holds the mode. */
    memcpy(field,x+24,8);
    field[8] = x[12];
}

/* Visit files backwards, as BUILDNEW did. LEGACY consumes each match and
 * shortens the searchable prefix even if it matched in the middle. For
 * spilled records we can reconstruct the number consumed for this key:
 * every later eligible file took the first remaining match. If any match
 * is still inside today's prefix it was inside every earlier (longer)
 * prefix. Thus the Nth such file takes the Nth matching XFCB. This also
 * handles duplicate XFCBs, without a directory-sized table of used bits. */
static const char *metadata(unsigned index, const byte *file, byte *field,
                            int legacy)
{
    unsigned i, h, rank, skip = 0, cached_matches = 0;
    byte *x;
    /* The first physical extent may have EX up to DPB.EXM. Default
     * lookup also requires a zero extent module (low six bits of S2).
     * Historical lookup tested EX alone. */
    if (file[12] > dir.extent_mask || (!legacy && (file[14] & 63))) return NULL;
    for (i = 0; i < remaining && i < SAVED_XFCBS; ++i) {
        if (!matches(passwords[i],file)) continue;
        if (legacy && consumed[i]) { ++cached_matches; continue; }
        copy_metadata(field,passwords[i]);
        if (legacy) { consumed[i] = 1; --remaining; }
        return NULL;
    }
    if (remaining <= SAVED_XFCBS) return NULL;
    h = bucket(file);
    if (!overflow[h]) return NULL;
    if (legacy && matched_overflow[h]) {
        for (i = index+1; i < dir.slots; ++i) {
            x = slot(i);
            if (!x) return read_error;
            if (x[0] == file[0] && x[12] <= dir.extent_mask &&
                !memcmp(x+1,file+1,11)) ++skip;
        }
        skip -= cached_matches;
    }
    rank = SAVED_XFCBS;
    for (i = overflow_start; i < dir.slots && rank < remaining; ++i) {
        x = slot(i);
        if (!x) return read_error;
        if (x[0] < 16 || x[0] >= LABEL) continue;
        ++rank;
        if (!matches(x,file)) continue;
        if (skip) { --skip; continue; }
        copy_metadata(field,x);
        if (legacy) { matched_overflow[h] = 1; --remaining; }
        break;
    }
    return NULL;
}

/* Expand from the end. Three input slots fit into every four output
 * slots, so a destination always lies at or above its unread source.
 * Interior holes retain their 31 non-status bytes. Slots beyond the
 * input prefix become E5 followed by zeros. */
static const char *place_entry(unsigned dest, unsigned last, byte *p, int *changed)
{
    unsigned src = dest - dest/4;
    byte next[32], *from;
    if (src < last) {
        from = slot(src);
        if (!from) return read_error;
        memcpy(next,from,32);
        if (*next == STAMP) *next = EMPTY;
    } else {
        memset(next,0,32);
        *next = EMPTY;
    }
    if (memcmp(p,next,32)) {
        memcpy(p,next,32);
        *changed = 1;
    }
    return NULL;
}

/* Within a four-slot record, the three extents own successive ten-byte
 * fields in slot three: two dates, a protection mode and a reserved byte.
 * Build the entire SFCB before replacing it. In particular CLEAR leaves
 * an already-correct sector alone. REMOVE only changes SFCB status and
 * the label's stamping bits (the historical 81h mask).
 *
 * ENABLE can resolve a cached XFCB while moving its file. Overflow
 * records can still be moving, so defer their lookup until all positions
 * are stable. Both passes preserve the tail of a partial physical sector. */
static const char *layout(int mode, unsigned last, int legacy, int lookup)
{
    unsigned sector = dir.sectors, end, pos, index;
    byte *record, *p, stamp[32];
    const char *error;
    int changed;
    while (sector) {
        --sector;
        if (sector_read(sector,output)) return read_error;
        changed = 0;
        for (end = sector_slots(sector); end; end -= 4) {
            record = output+32*(end-4);
            if (mode == REMOVE) {
                for (pos = 0; pos < 4; ++pos) {
                    p = record+32*pos;
                    if (*p == STAMP) { *p = EMPTY; changed = 1; }
                    if (*p == LABEL && (p[12] & 0x7e)) {
                        p[12] &= 0x81;
                        changed = 1;
                    }
                }
                continue;
            }
            memset(stamp,0,32);
            stamp[0] = STAMP;
            for (pos = 3; pos; ) {
                --pos;
                index = sector*per_sector + (end-4) + pos;
                p = record+32*pos;
                if (mode == ENABLE) {
                    error = place_entry(index,last,p,&changed);
                    if (error) return error;
                }
                if (lookup && remaining && *p < 16) {
                    error = metadata(index,p,stamp+1+pos*10,legacy);
                    if (error) return error;
                }
            }
            p = record+96;
            if (memcmp(p,stamp,32)) {
                memcpy(p,stamp,32);
                changed = 1;
            }
        }
        if (changed) {
            error = write_output(sector);
            if (error) return error;
        }
    }
    return NULL;
}

static const char *rewrite(int legacy)
{
    unsigned i, used = 0, last = 0, packed_start = 0;
    int mode = ENABLE, answer;
    byte *e;
    const char *error;
    per_sector = dir.sector_bytes/32;
    e = slot(3);
    if (!e) return read_error;
    if (*e == STAMP) {
        say("Directory already re-formatted.\r\n");
        answer = ask("Do you want to recover time/date directory space");
        if (answer < 0) return NULL;
        if (answer) mode = REMOVE;
        else {
            if (ask("Do you want the existing time stamps cleared") != 1) return NULL;
            mode = CLEAR;
        }
    }

    /* Read through the last sector before writing. A late protected label,
     * a bad status byte or insufficient room must leave the disk untouched.
     * CLEAR needs a complete stamp layout. ENABLE reclaims isolated stamps. */
    for (i = 0; i < dir.slots; ++i) {
        e = slot(i);
        if (!e) return read_error;
        if (mode == CLEAR && ((i & 3) == 3) != (*e == STAMP))
            return "Incomplete timestamp directory.";
        if (!live(e)) continue;
        if (*e > LABEL) return "Unrecognized directory entry.";
        if (*e == LABEL && !authorized(e)) return "Wrong password.";
        if (mode != REMOVE && *e >= 16 && *e < LABEL) {
            if (xc_count < SAVED_XFCBS) memcpy(passwords[xc_count],e,32);
            else {
                if (xc_count == SAVED_XFCBS) {
                    overflow_start = i;
                    packed_start = used;
                }
                overflow[bucket(e)] = 1;
            }
            ++xc_count;
        }
        ++used;
        last = i+1;
    }
    if (mode == ENABLE) {
        if (used > dir.slots/4*3) return "Not enough room in directory.";
        if (last > dir.slots/4*3) {
            error = compact(used);
            if (error) return error;
            last = used;
            overflow_start = packed_start;
        }
        /* Each group of three input entries gains a fourth slot. */
        overflow_start += overflow_start/3;
    }
    remaining = xc_count;
    if (mode == ENABLE && xc_count > SAVED_XFCBS) {
        error = layout(ENABLE,last,legacy,0);
        if (error) return error;
        mode = CLEAR; /* All XFCBs now occupy their final on-disk slots. */
    }
    return layout(mode,last,legacy,1);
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
    cleanup = disk_close(&write_attempted);
    if (error) {
        say("ERROR: ");
        say(error);
        say("\r\n");
    }
    if (error && write_attempted) say("Directory may be partially converted.\r\n");
    if (cleanup) {
        if (!error && write_attempted) say("Directory written.\r\n");
        if (cleanup & CLOSE_QUEUE) say("Cleanup failed: cannot release disk queue.\r\n");
        if (cleanup & CLOSE_RESET) say("Cleanup failed: cannot reset disk system.\r\n");
        if (cleanup & CLOSE_DRIVE) say("Cleanup failed: cannot restore original drive.\r\n");
    }
    if (error || cleanup) say("INITDIR TERMINATED.\r\n");
    return error != 0 || cleanup != 0;
usage:
    say("Usage: INITDIR d: {[LEGACY]}  or  INITDIR [HELP]\r\n");
    return 1;
}
