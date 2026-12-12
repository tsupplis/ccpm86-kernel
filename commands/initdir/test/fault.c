/* fault.py runs one command per process against this four-sector RAM disk.
 * The drive argument selects the fault; all sectors are zero-based.
 *
 * A..D: partial write in sector 0..3, then successful rollback.
 * E:    partial write in sector 2; restoring sector 1 also fails.
 * F:    all writes succeed, then disk reset fails during cleanup.
 * G:    partial write in sector 1, rollback succeeds, then reset fails.
 *
 * snapshot always contains the pre-edit bytes. Only disk changes on writes.
 * This file checks the resulting media and I/O sequence; fault.py checks
 * the command's exit status and user-visible account of the outcome.
 */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../disk.h"

enum { SECTORS = 4, BYTES = 128 };
static byte snapshot[SECTORS][BYTES], disk[SECTORS][BYTES];
static unsigned fail_at, writes, restores;
static int fail_restore, cleanup_test;

const char *disk_open(unsigned drive, struct directory *dir)
{
    unsigned i;
    assert(drive <= 6);
    cleanup_test = drive >= 5;
    fail_restore = drive == SECTORS;
    fail_at = drive == 6 ? 1 : (fail_restore ? 2 : drive);
    dir->slots = SECTORS * BYTES / 32;
    dir->sectors = SECTORS;
    dir->sector_bytes = BYTES;
    dir->extent_mask = 0;
    /* One file per sector forces a real change in all four sectors when
     * timestamping reserves the fourth slot in each 128-byte record. */
    for (i = 0; i < SECTORS; ++i) {
        memset(snapshot[i], 0xe5, BYTES);
        snapshot[i][0] = 0;
        memcpy(snapshot[i] + 1, "TEST    DAT", 11);
        snapshot[i][9] = 'A' + i;
    }
    memcpy(disk, snapshot, sizeof disk);
    return NULL;
}

void slot_read(unsigned index, byte *entry)
{
    assert(index < SECTORS * BYTES / 32);
    memcpy(entry, snapshot[index / 4] + 32 * (index % 4), 32);
}

void sector_read_saved(unsigned i, byte *data)
{
    assert(i < SECTORS);
    memcpy(data, snapshot[i], BYTES);
}

int sector_write(unsigned i, byte *data)
{
    assert(i == writes++ && i <= fail_at);
    /* Transfer through byte 96 (the timestamp marker), then report an error.
     * The failing sector must really differ from its saved copy. */
    memcpy(disk[i], data, i == fail_at ? 97 : BYTES);
    assert(memcmp(disk[i], snapshot[i], BYTES));
    return i == fail_at;
}

int sector_restore(unsigned i)
{
    /* The failing write may already be visible. Rollback must include it
     * and continue back to sector zero even if a later restore fails. */
    assert(i < SECTORS && i == fail_at - restores);
    ++restores;
    if (fail_restore && i == 1) return 1;
    memcpy(disk[i], snapshot[i], BYTES);
    return 0;
}

unsigned disk_close(int *write_attempted)
{
    unsigned i;
    /* F and G return the same cleanup status after different write outcomes.
     * The caller must retain any earlier write error when reporting it. */
    if (cleanup_test) {
        assert(writes && (fail_at >= SECTORS ? !restores : restores == writes));
        *write_attempted = 1;
        return CLOSE_RESET;
    }
    /* Compare every sector, including the suffix never reached by writes.
     * Only the deliberately unrestorable sector in E may differ. */
    assert(writes == fail_at + 1 && restores == writes);
    for (i = 0; i < SECTORS; ++i) {
        int changed = memcmp(disk[i], snapshot[i], BYTES) != 0;
        assert(changed == (fail_restore && i == 1));
    }
    *write_attempted = writes != 0;
    puts("Disk verified and closed.");
    return 0;
}

int read_line(char *text, int capacity, int secret)
{
    assert(!secret && capacity >= 2);
    strcpy(text, "y");
    return 1;
}

void say(const char *text)
{
    fputs(text, stdout);
}
