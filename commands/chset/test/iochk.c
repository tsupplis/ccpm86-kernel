/* Exercise the production header reader and writer with controlled BDOS results. */
#include <stdio.h>
#include <string.h>
#include "cpmfunc.h"

extern int get_settings(char *);
extern int set_fields(char *);

int _EXTERR;
static char *dma;
static int opens, closes, reads;
static int read_error, close_error, protect_write;

int __CPMIF(int fn, unsigned arg)
{
    char *fcb = (char *)arg;
    _EXTERR = 0;
    switch (fn) {
    case F_OPEN:
        ++opens;
        if (protect_write) fcb[7] |= 0x80;
        break;
    case F_CLOSE:
        ++closes;
        _EXTERR = close_error;
        break;
    case F_DMASET:
        dma = (char *)arg;
        break;
    case F_READRAND:
        ++reads;
        memset(dma, 0, 128);
        _EXTERR = read_error;
        break;
    case C_WRITESTR:
        break;
    default:
        _EXTERR = -1;
    }
    return _EXTERR & 0xff;
}

static int fail(const char *message)
{
    puts(message);
    return 1;
}

int main(void)
{
    char record[25];
    int status;

    memset(record, 0, sizeof(record));
    if (get_settings(record) || opens != 1 || closes != 1 || reads != 1)
        return fail("query should open, read and close once");

    read_error = 0x08ff;
    if (get_settings(record) != read_error || closes != 2 || reads != 2)
        return fail("read error should close the open file");

    /* SUSPEND=ON on a file BDOS could open only for reading. */
    read_error = 0;
    protect_write = 1;
    memset(record + 20, 0xff, 5);
    record[22] = 0;
    status = set_fields(record);
    if (status != 0x07ff || closes != 3 || opens != 3)
        return fail("password retry should close the read-only open");
    close_error = 0x05ff;
    if (set_fields(record) != close_error || closes != 4 || opens != 4)
        return fail("close error should propagate instead of prompting");
    puts("CHSET I/O checks passed");
    return 0;
}
