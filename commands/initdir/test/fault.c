/* Each invocation uses a fresh four-sector disk. Its live prefix fits
 * without compaction, so ENABLE must expand towards sector zero. Compute
 * the complete expected sectors independently from the original entries.
 * On a fault, check which bytes were transferred and that I/O stopped. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../disk.h"

enum { SECTORS = 4, BYTES = 128 };
static byte before[SECTORS*BYTES], disk[SECTORS*BYTES], expected[SECTORS*BYTES];
static unsigned scenario, writes;
static int failed;

const char *disk_open(unsigned drive, struct directory *dir)
{
    unsigned i;
    byte *p;
    const unsigned files[] = {0,1,6,9};
    scenario = drive;
    dir->slots = SECTORS*4;
    dir->sectors = SECTORS;
    dir->sector_bytes = BYTES;
    dir->extent_mask = 0;
    memset(before,0xe5,sizeof before);
    for (i = 0; i < 4; ++i) {
        p = before+32*files[i];
        memset(p,0,32);
        memcpy(p+1,"TEST    DAT",11);
        p[1] = 'A'+i;
    }
    if (drive == 8) {
        /* A protected label at the very end must still precede any write. */
        p = before+15*32;
        memset(p,0,32);
        *p = 32;
        p[23] = 'X';
    }
    if (drive == 9) {
        /* Put the only file at the end so ENABLE must compact. */
        memset(before,0xe5,sizeof before);
        memset(before+15*32,0,32);
    }
    memcpy(disk,before,sizeof disk);
    for (i = 0; i < dir->slots; ++i) {
        unsigned src = i-i/4;
        p = expected+32*i;
        if ((i & 3) == 3) *p = 33;
        else if (src < 10) memcpy(p,before+32*src,32);
        else *p = 0xe5;
    }
    return NULL;
}

int sector_read(unsigned i, byte *p)
{
    static int scanned_last;
    assert(!failed && i < SECTORS);
    if ((scenario == 4 && i == 3) || (scenario == 7 && writes == 1)) {
        failed = 1;
        return 1;
    }
    memcpy(p,disk+BYTES*i,BYTES);
    /* Simulate different readable media after preflight. The compactor
     * must stop at the directory boundary if a counted entry vanishes. */
    if (scenario == 9 && scanned_last) memset(p,0xe5,BYTES);
    if (i == SECTORS-1) scanned_last = 1;
    return 0;
}

int sector_write(unsigned i, byte *p)
{
    unsigned bytes = BYTES;
    assert(!failed && i == SECTORS-1-writes);
    assert(!memcmp(p,expected+BYTES*i,BYTES));
    if (i == scenario || (scenario == 6 && i == 1)) {
        /* Include the SFCB marker in a deliberately short transfer. */
        bytes = 97;
        failed = 1;
    }
    memcpy(disk+BYTES*i,p,bytes);
    ++writes;
    return failed;
}

unsigned disk_close(int *write_attempted)
{
    unsigned i, cut;
    unsigned fail_sector = scenario == 6 ? 1 : scenario;
    if (scenario <= 3 || scenario == 6) {
        assert(failed && writes == SECTORS-fail_sector);
        for (i = 0; i < SECTORS; ++i) {
            cut = i > fail_sector ? BYTES : (i == fail_sector ? 97 : 0);
            assert(!memcmp(disk+BYTES*i,expected+BYTES*i,cut));
            assert(!memcmp(disk+BYTES*i+cut,before+BYTES*i+cut,BYTES-cut));
        }
    } else if (scenario == 7) {
        assert(failed && writes == 1);
        assert(!memcmp(disk,before,3*BYTES));
        assert(!memcmp(disk+3*BYTES,expected+3*BYTES,BYTES));
    } else if (scenario == 5) {
        assert(!failed && writes == SECTORS && !memcmp(disk,expected,sizeof disk));
    } else {
        assert(!writes && !memcmp(disk,before,sizeof disk));
        assert(failed == (scenario == 4));
    }
    *write_attempted = writes != 0;
    puts("Disk verified and closed.");
    return (scenario == 5 || scenario == 6) ? CLOSE_RESET : 0;
}

int read_line(char *text, int capacity, int secret)
{
    assert(capacity >= 2 && (!secret || scenario == 8));
    strcpy(text,"y");
    return 1;
}

void say(const char *text)
{
    fputs(text,stdout);
}
