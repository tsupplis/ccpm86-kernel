/* layout.py supplies two initially identical files in a temporary directory.
 * "before" is the immutable snapshot; every slot and sector read comes from
 * it, even after writes to "after". Each process edits drive B once. The
 * runner compares all of "after" with an independently constructed image,
 * including padding at the end of the last physical sector.
 */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "../disk.h"

static FILE *saved, *target;
static unsigned size;
static int wrote;

const char *disk_open(unsigned drive, struct directory *dir)
{
    assert(drive == 1);
    saved = fopen("before", "rb");
    target = fopen("after", "r+b");
    assert(saved && target);
    /* SLOTS counts 32-byte entries; SECTOR_BYTES is the physical I/O unit.
     * Round the transfer count up so sentinel bytes past the final valid
     * slot are present. EXM=1 lets the fixture test the EX=1 boundary. */
    size = dir->sector_bytes = atoi(getenv("SECTOR_BYTES"));
    dir->slots = atoi(getenv("SLOTS"));
    dir->sectors = (dir->slots*32 + size-1)/size;
    dir->extent_mask = 1;
    return NULL;
}
unsigned disk_close(int *write_attempted)
{
    *write_attempted = wrote;
    assert(fclose(saved) == 0 && fclose(target) == 0);
    return 0;
}

/* Both read interfaces use byte offsets from the directory start. Long
 * offsets keep the final sectors of the >64 KiB fixture addressable. */
static void fetch(long offset, byte *buf, unsigned count)
{
    assert(fseek(saved, offset, SEEK_SET) == 0);
    assert(fread(buf, 1, count, saved) == count);
}
void slot_read(unsigned i, byte *e) { fetch(32L*i, e, 32); }
void sector_read_saved(unsigned i, byte *p) { fetch((long)size*i, p, size); }
int sector_write(unsigned i, byte *p)
{
    wrote = 1;
    assert(fseek(target, (long)size*i, SEEK_SET) == 0);
    return fwrite(p, 1, size, target) != size;
}
/* These fixtures require successful writes. A rollback is an unexpected
 * failure here; fault.c supplies the backend for rollback scenarios. */
int sector_restore(unsigned i) { (void)i; abort(); }
void say(const char *s) { fputs(s, stdout); }
/* Accept the initial reformat question. File XFCBs carry protection modes,
 * but these fixtures have no password-protected directory label. */
int read_line(char *s, int cap, int secret)
{
    assert(cap >= 2 && !secret);
    s[0] = 'Y';
    s[1] = 0;
    return 1;
}
