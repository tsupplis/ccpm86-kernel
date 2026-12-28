/* Host fixture for the streaming converter. Every read observes previous
 * writes to the same image, including source/destination overlap. The
 * runner verifies the whole image and padding in the final sector. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "../disk.h"

static FILE *target;
static unsigned size;
static int wrote;

const char *disk_open(unsigned drive, struct directory *dir)
{
    assert(drive == 1);
    target = fopen("after", "r+b");
    assert(target);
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
    if (getenv("EXPECT_NO_WRITE")) assert(!wrote);
    *write_attempted = wrote;
    assert(fclose(target) == 0);
    return 0;
}

/* Long byte offsets exercise directories larger than a near segment. */
int sector_read(unsigned i, byte *buf)
{
    assert(fseek(target, (long)size*i, SEEK_SET) == 0);
    return fread(buf, 1, size, target) != size;
}
int sector_write(unsigned i, byte *p)
{
    wrote = 1;
    assert(fseek(target, (long)size*i, SEEK_SET) == 0);
    return fwrite(p, 1, size, target) != size;
}
void say(const char *s) { fputs(s, stdout); }
/* Accept the initial reformat question. File XFCBs carry protection modes,
 * but these fixtures have no password-protected directory label. */
int read_line(char *s, int cap, int secret)
{
    static unsigned answer;
    const char *answers = getenv("ANSWERS");
    if (!answers) answers = "Y";
    assert(cap >= 2 && !secret && answers[answer]);
    s[0] = answers[answer++];
    s[1] = 0;
    return 1;
}
