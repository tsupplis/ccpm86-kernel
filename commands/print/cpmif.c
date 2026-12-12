#include <regs.h>

/* PRINT uses AL as the BDOS status and inspects AX and CX for extended
 * results. The small-model caller supplies near pointers relative to DS. */
int _EXTERR, _SYSERR;

int __CPMIF(int function, unsigned argument)
{
    union REGS regs;
    struct SREGS segments;

    segread(&segments);
    regs.x.ds = segments.ds;
    regs.x.es = segments.es;
    regs.x.cx = function;
    regs.x.dx = argument;
    sysint(0xe0, &regs, &regs);
    _EXTERR = regs.x.ax;
    _SYSERR = regs.x.cx;
    return regs.h.al;
}
