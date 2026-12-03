#ifndef RUNZ80_GUEST_H
#define RUNZ80_GUEST_H

#include "z80.h"

#define COM_BASE  0x0100U
#define BDOS_GATE 0xf900U
#define WARM_BOOT (BDOS_GATE + 3U)

/* The CP/M backend owns this process's guest segment and DMA binding. */
const char *guest_init(z80 *cpu);
void guest_copy(unsigned address, const void *data, unsigned size);
void guest_arguments(const char *host_tail);
void guest_enter(void);
void guest_leave(void);
int guest_call(z80 *cpu);

#endif
