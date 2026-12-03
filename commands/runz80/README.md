# RUNZ80

RUNZ80 is a software Z80 interpreter for CP/M 2.2 COM programs. The first
development target is CCP/M-86 Native TMP on an 8088. The same CMD passed the
instruction, argument and file-copy checks on CP/M-86 1.1 in PCE with 640 KiB
of RAM. The 128 KiB profile reported insufficient memory at load time.

    make -C commands/runz80
    RUNZ80 [d:]program[.COM] [arguments]

Each process has its own 64 KiB EXTRA group. The guest image starts at 0100h
and can reach F8FFh (496 records, 62 KiB). The native interpreter, C runtime
and native stack are outside this group.

| Source | Responsibility |
| --- | --- |
| `z80.c`, `z80.h` | Instruction execution, registers and memory/port callbacks |
| `cmdtail.c` | Counted command tail and default FCBs at 005Ch and 006Ch |
| `runz80.c` | Filename, binary image loading and guest execution loop |
| `cpm86.c` | EXTRA group access, page zero, console and FCB services, DMA ownership |

`CALL 5` supports termination (0), console (1, 2, 6, 9, 11), CP/M version
(12), FCB operations (15–22, including directory search), current drive (25),
DMA offset (26), random read/write (33/34), file size (35), set random record
(36) and random write with zero fill (40). Native BDOS receives FCB and DMA addresses in the
guest segment. Version returns 0022h. Warm boot returns to TMP. Port reads
return FFh and port writes are ignored.

The guest receives the original argument text following the COM name, including
its separating whitespace. The first two operands also populate the default
FCBs, with drive prefixes and CP/M wildcards. Remaining CP/M 2.2 BDOS services
and BIOS character calls are future work.

## Tests

With the project media built, `make -C commands/runz80 check-live` boots one
disposable Native TMP image in PCE. Override `PCE` for a headless binary.
The runner and RUNZ80-specific guest fixtures are in `tests/`. They check
instructions, loader limits, arguments, sequential copying, wildcard search
and random file access. The host checks the modified files byte for byte.
Pass optional guest programs through `TEST_ARGS`:

- `--prelim /path/to/prelim.com` runs Frank Cringle's preliminary instruction exerciser.
- `--assembler /path/to/asm.com` runs Digital Research ASM 2.0 and verifies
  that it replaces an existing HEX file with the expected object code.

## CPU source

The core is adapted from Nicolas Allemand's MIT-licensed
[superzazu/z80 at d64fe10](https://github.com/superzazu/z80/tree/d64fe10a2274e5e40019b1086bf7d8990cbc5f23).
The local port uses C89 declaration syntax, Aztec's fixed-width integer
header, integer booleans and explicit byte/word conversions for 16-bit
arithmetic. The compiler's switch table is enlarged for the 256-opcode
decoder. The original copyright and permission notice is in [LICENSE.md](LICENSE.md).
