/* CP/M-86 backend. The interpreter sees only 16-bit guest offsets. */
#include <string.h>
#include <regs.h>
#include <x86.h>
#include "guest.h"

static unsigned ram, host_ds;
static unsigned saved_base, saved_offset;
static const unsigned char zeros[256] = {0};

static uint8_t read_byte(void *context, uint16_t address)
{
    return (uint8_t)peekb(address, *(unsigned *)context);
}

static void write_byte(void *context, uint16_t address, uint8_t value)
{
    pokeb(address, *(unsigned *)context, value);
}

/* No physical I/O ports are exposed to a transient CP/M program. */
static uint8_t port_in(z80 *cpu, uint8_t port)
{
    (void)cpu;
    (void)port;
    return 0xff;
}

static void port_out(z80 *cpu, uint8_t port, uint8_t value)
{
    (void)cpu;
    (void)port;
    (void)value;
}

void guest_copy(unsigned address, const void *data, unsigned size)
{
    if (size != 0)
        movblock((unsigned)data, host_ds, address, ram, size);
}

static void native_call(unsigned function, unsigned parameter, union REGS *r)
{
    memset(r, 0, sizeof *r);
    r->x.ds = ram;
    r->x.es = ram;
    r->x.cx = function;
    r->x.dx = parameter;
    sysint(0xe0, r, r);
}

const char *guest_init(z80 *cpu)
{
    struct SREGS segments;
    unsigned page, length;
    char tail[128];

    segread(&segments);
    host_ds = segments.ds;
    /* The EXTRA descriptor gives the inclusive last offset and base segment. */
    ram = peekw(0x0f, host_ds);
    if (!ram || peekw(0x0c, host_ds) != 0xffffU || peekb(0x0e, host_ds))
        return "RUNZ80 requires a 64 KiB EXTRA group";
    for (page = 0; page < 256; ++page)
        guest_copy(page << 8, zeros, sizeof zeros);

    z80_init(cpu);
    cpu->userdata = &ram;
    cpu->read_byte = read_byte;
    cpu->write_byte = write_byte;
    cpu->port_in = port_in;
    cpu->port_out = port_out;
    cpu->pc = COM_BASE;
    cpu->sp = 0xfffeU;      /* A top-level RET pops the zero warm-boot vector. */
    pokeb(0, ram, 0xc3);
    pokew(1, ram, WARM_BOOT);
    pokeb(5, ram, 0xc3);
    pokew(6, ram, BDOS_GATE);
    pokeb(BDOS_GATE, ram, 0xc9); /* RET after the native service completes. */
    /* Aztec tokenizes a copy for argv. Read the original counted tail
     * before file I/O can reuse the native default DMA at 0080h. */
    length = (unsigned char)peekb(0x80, host_ds);
    if (length >= sizeof tail)
        return "Invalid native command tail";
    if (length)
        movblock(0x81, host_ds, (unsigned)tail, host_ds, length);
    tail[length] = 0;
    guest_arguments(tail);
    return NULL;
}

void guest_enter(void)
{
    union REGS r;
    unsigned drive;
    native_call(25, 0, &r);
    drive = r.h.al;
    native_call(32, 0xff, &r);
    pokeb(4, ram, (r.h.al << 4) | drive);
    native_call(52, 0, &r);
    saved_base = r.x.es;
    saved_offset = r.x.bx;
    native_call(51, ram, &r);
    native_call(26, 0x80, &r);
}

void guest_leave(void)
{
    union REGS r;
    native_call(51, saved_base, &r);
    native_call(26, saved_offset, &r);
}

/* Return zero for an unimplemented service. No guest number is sent to
 * native BDOS until its argument convention has been checked here. */
int guest_call(z80 *cpu)
{
    union REGS r;
    unsigned de = ((unsigned)cpu->d << 8) | cpu->e;
    unsigned result = 0xffffU;
    unsigned address;

    switch (cpu->c) {
    case 12:
        result = 0x22;
        break;
    case 9:
        address = de;
        while (peekb(address, ram) != '$') {
            if (address == 0xffffU)
                goto done;
            ++address;
        }
        native_call(9, de, &r);
        result = r.x.bx;
        break;
    case 15: case 16: case 19: case 20: case 21: case 22:
    case 33: case 34: case 35: case 36: case 40:
        if (de > 0x10000UL - 36)
            break;
        native_call(cpu->c, de, &r);
        result = r.x.bx;
        break;
    case 17:
        /* BDOS saves this 33-byte search FCB for subsequent function 18s. */
        if (de > 0x10000UL - 33)
            break;
        native_call(17, de, &r);
        result = r.x.bx;
        break;
    case 26:
        if (de > 0xff80U)
            break;
        /* fall through */
    case 1: case 2: case 6: case 11: case 18: case 25:
        native_call(cpu->c, de, &r);
        result = r.x.bx;
        if (cpu->c == 11 && r.h.al)
            result = 0xff;
        break;
    default:
        return 0;
    }
done:
    cpu->a = cpu->l = (uint8_t)result;
    cpu->b = cpu->h = (uint8_t)(result >> 8);
    return 1;
}
