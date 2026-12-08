# Concurrent CP/M-86 and Concurrent CP/M-816 3.1 Kernels and Tools

**Disk Images are now available as part of the project releases, ready to use !**
**Full Source Build**

## Synopsis

This project rebuilds Digital Research’s Concurrent CP/M-86 3.1 for the IBM PC
and XT. **On a NEC V20 or V30, it boots as Concurrent CP/M-816 and provides a
multitasking CP/M-80 environment.** Unmodified 8080 CP/M 2.2 applications can
run on separate consoles alongside native CP/M-86 commands. The PC-MODE
edition can also run supported DOS programs at the same time.

On an 8086 or 8088, or when Z80 code needs to be executed `RUNZ80 NAME.COM` runs CP/M 2.2 
programs using a software Z80 with a 62 KiB TPA. It ships on the 320 KiB tools disk, the
1.44 MB native system disk and the 1.44 MB development companion.
It is of course much slower than V20 native speed but benefit from direct OS native services.

Use `.zpm` to distinguish a Z80 program from a `.com` with the same base name.
`RUNZ80 NAME` tries `NAME.ZPM` first and falls back to `NAME.COM` if absent.
An explicit extension, as in `RUNZ80 NAME.COM`, selects only that file. [RUNZ80](commands/runz80/README.md)

## CCP/M-816 — multitasking CP/M-80

Start a calculation on console 0, press `Ctrl+Alt+2` to switch to console 1,
and start a second program. The first calculation keeps running. Each CP/M-80
program gets its own relocatable 64 KiB address space. CCP/M schedules the
programs and manages their console and file I/O.

| Boot personality | On an 8086/8088 | Additional capability on a V20/V30 |
| --- | --- | --- |
| Native TMP | CP/M-86 commands and SUB scripts | Type `NAME.COM` to run a CP/M-80 program directly. `RUN80 NAME.COM` also works. |
| PC-MODE (PCTMP) | CP/M-86 commands, SUB scripts and supported DOS programs | Use `RUN80 NAME.COM` for CP/M-80. Typing `NAME.COM` selects DOS. |

Both images detect the CPU at boot. On the 320 KiB PC-MODE edition, mount
`ccpmtools.img` in B: and use `B:RUN80 A:NAME.COM` for a program on A:.
The guest supports 8080 instructions, CP/M 2.2 file calls, raw console I/O
and the assigned printer. Applications using direct disk BIOS calls, auxiliary
devices or IOBYTE redirection need adaptation. While guests are active, native
programs must preserve the NEC mode flag and the kernel’s E8h/E9h vectors.
CP/M 3-specific services are deferred. Concurrency has been tested in PCE;
physical V20/V30 verification is pending. [Guest API](api.md#cpm-80-guest-interface)

## PC-MODE is back — DOS programs on Concurrent CP/M-86!

**The default system now includes PC-MODE: run supported DOS `.COM` and `.EXE`
programs alongside native CP/M-86 `.CMD` commands, from the same shell.**
This brings a major part of the system's heritage into the normal source build
and floppy distribution... with plenty of fixes and patches.

<p align="center">
<img src="images/pcmode.png" alt="Microsoft Macro Assembler 1.10 running under PC-MODE on Concurrent CP/M-86" width="85%">
<br><sub>Microsoft Macro Assembler 1.10 running under PC-MODE in PCE</sub>
</p>

- **A familiar shell:** PCTMP includes command-line editing and recall, `?` help,
  `CLS`, `SYSDISK`, startup scripts and configurable `SETDEF` search order.
- **DOS text applications get all 25 rows.** Returning to the shell restores the
  native 24-row console and status line. DOS/BIOS services connect to the shared XIOS.
- **DOS development tools are included:** MASM, LIB, LINK, LINKCMD, LINKEXE,
  EXE2BIN and Microsoft BASIC have their own `ccpmdos.img` companion disk.
  `BATCH.CMD` is included on the system disks for BAT execution.
- **Two personalities, one build:** `make` produces both the PC-MODE system
  (`ccpm86.img`) and a native TMP alternative (`ccpmnative.img`). Choose at boot.

With the project's `pcfloppy` launcher, boot PC-MODE and mount the DOS tools:

```sh
pcfloppy ccpm86.img ccpmdos.img
```

PC-MODE supports a bounded DOS/BIOS subset; application compatibility varies.
The supplied disks use the CP/M filesystem—DOS FAT support is not enabled.

EXE loading fixes the same [DOS Plus defect](https://www.seasip.info/Cpm/dosplus_exe.html): headers need not be 512-byte aligned.

See the [API tables](api.md) for DOS, BIOS and native interrupt coverage.
See [patch notes](patches.md#pc-mode-and-loader-hardening) for the implementation
and verification details, and [distributions](#distributions) for all ten disks.

<p align="center">
<img src="images/ccpm86.png" alt="Concurrent CP/M-86 3.1 running in PCE" width="48%">
<img src="images/windows.png" alt="Overlapping console windows" width="48%">
<br><sub>Concurrent CP/M-86 3.1 &nbsp;·&nbsp; Console windows</sub><br>
<img src="images/fm.png" alt="File Manager" width="48%">
<img src="images/hdmaint.png" alt="HDMaint" width="48%">
<br><sub>File Manager &nbsp;·&nbsp; Hard Drive Utility</sub><br>
<img src="images/setup.png" alt="XIOS configuration menu" width="48%">
<img src="images/dskmaint.png" alt="Disk Maintenance" width="48%">
<br><sub>System setup &nbsp;·&nbsp; Disk Maintenance</sub>
<br><img src="images/basic.png" alt="Microsoft BASIC 5.50" width="48%">
<br><sub> Microsoft BASIC 5.50</sub>
<br><img src="images/rose.png" alt="Rose screenshot" width="48%">
<br><sub>Rose</sub>
</p>


| Goal | Distribution |
| --- | --- |
| Full source distribution | Kernel, nine RSPs, most commands; gaps below |
| CCP/M-816 | Multitasking CP/M-80 on NEC V20/V30 in the native and PC-MODE images |
| PC-MODE | DOS COM/EXE execution, PCTMP shell, DOS development disk; native TMP boot alternative |
| Additional tools | ASM80, HEXCOM, DREDIX, DR development chain, Microsoft BASIC 5.50 |
| Y2K components | SDIR, DATE, SHOW, TOD for CCP/M-86 3.2 through Concurrent DOS 4.1; 3.1 fixes included |
| Usability and Bug fixes| CP/M Plus usability, known problem fixes (like the failing sysdisk on systems with 2 floppies and a hard disk) ... |
| Storage | The XIOS supports native **720K/1.2M/1.44M**  (compatible with 144FEAT2, no need for specific bootloader),and also supports CP/M Partitions up to 31.5MB and is forward compatible with CDOS 4.1  ... |

Alongside PC-MODE, the current version includes:
- Enhanced SUBMIT
- CP/M Plus mapped and direction keys command line recall and editing,
- CP/M Plus setdef style configurability
- CP/M Plus style Input/Ouput redirection with put/get/rdr commands
- CP/M Plus style paging for DIR, SDIR, TYPE
- Support for CGA, EGA modes even on VGA card,
- Y2K compliance,
- CLIs for floppy copy, format and more
- New terminal commands (cls, sysdisk)
- and many other patches ...

These additions make the system easier to use while preserving its native CP/M workflow.

## Command line conveniences

The TMP and PCTMP prompts accept 128 characters and wait for Return at the limit.

Buffered console input supports cursor movement, insertion, deletion and
recall of the last nonempty line on each console:

| Key | Action |
| --- | --- |
| Left / Ctrl-A | Move one character left |
| Right / Ctrl-F | Move one character right |
| Home / End | Go to the beginning / end |
| Up / Ctrl-W | Recall the last line when empty; otherwise go to the end |
| Backspace / Rubout | Delete left of the cursor |
| Delete / Ctrl-G | Delete at the cursor |
| Ctrl-K / Ctrl-X | Delete to the right / left of the cursor |
| Ctrl-B | Toggle between beginning and end |
| Ctrl-U / Ctrl-R | Cancel the line / retype it on a new line |

Return accepts the whole line from any cursor position. The editor also
serves applications using BDOS Function 10; raw-input applications keep
their own keys. There is one saved line per console, not a history list.

At the shell prompt, `?` lists common commands and `? PIP` opens `HELP PIP`
when HELP is installed. Command errors identify missing commands, unavailable
drives, invalid names, resource limits and malformed executables.

`SETDEF` controls each console's command search path and file order:

| Command | Effect |
| --- | --- |
| `SETDEF` | Show current settings |
| `SETDEF *,A:,C:` | Search the current drive, then A: and C: |
| `SETDEF [ORDER=(CMD,SUB)]` | Search CMD, then SUB on each drive |
| `SETDEF [ORDER=(CMD,DOS)]` | PC-MODE default. Search CMD, COM, EXE, BAT on each drive |
| `SETDEF [ORDER=(CMD,SUB,DOS)]` | Search CMD, SUB, COM, EXE, BAT on each drive |
| `SETDEF [ORDER=(CMD,COM)]` | Native TMP. Search CMD then CP/M-80 COM on each drive |
| `SETDEF * [ORDER=(CMD)]` | Search only the current drive for CMD commands, then the system fallback |

Resident commands take priority; an explicit drive bypasses the path.
The system disk remains the final fallback. `SYSDISK` selects that disk
globally, while SETDEF settings are local to each console and last until
changed or rebooted. Add SETDEF to `STARTUP.nnn` for persistent preferences.

Automatic SUB execution requires the rebuilt `SUBMIT.CMD` on the search
path. An explicit `.SUB` runs a script even when SUB is absent from the search
order. Native TMP defaults to CMD. On a NEC V20 or V30, type `NAME.COM` to
run an 8080 CP/M program. Use `CMD,COM` or `CMD,SUB,COM` for bare names.

Loading commands from other drives preserves the working drive and user.
See `HELP SETDEF` and [Patches](patches.md) for details and limitations.

`PUT`, `GET` and `RDR` redirect a program's console output, input or both,
using a bracket prefix like the other Digital Research tools (`ccpmext.img`):

| Command | Effect |
| --- | --- |
| `PUT [out{,A}{,E\|EO}] cmd` | Write the program's console output to `out`; `A` appends, `E`/`EO` also shows it |
| `GET [in{,E\|EI}] cmd` | Read the program's console input from `in`; `E`/`EI` echoes it |
| `RDR [in,out{,A}{,E\|EI\|EO}] cmd` | Both at once |

```
B>PUT [DIR.TXT] SDIR.CMD *.CMD
B>PUT [BUILD.LOG,A,EO] ASM86.CMD MYPROG
B>GET [KEYS.IN] PIP.CMD
B>RDR [KEYS.IN,PIP.LOG] PIP.CMD
```

`cmd` must be a native `.CMD` program. Resident `DIR` and the shell built-in
`CLS` are not redirected; use `DIR.CMD` or `SDIR.CMD` for directory output.
`TYPE` runs the external `TYPE.CMD` and can be redirected. DOS programs
(`.COM`, `.EXE`) run by PC-MODE cannot be redirected, because PC-MODE
handles their console calls itself. Only the console of the caller is
affected. See `HELP PUT`, `HELP GET` and `HELP RDR`.

## Distributions

Both bootable kernel editions require **640 KiB of conventional RAM**. They
load at segment `0400h`, with the application pool above the resident system.

| Kernel edition | Conventional RAM required | Application memory available | `memmax` per native process |
| --- | ---: | ---: | ---: |
| Native TMP | 640 KiB | 499.6 KiB | 256 KiB |
| PC-MODE/PCTMP | 640 KiB | 473.0 KiB | 256 KiB |

Available memory is the total initial pool reported by GENCCPM. Running
programs share it. A process may receive less than `memmax` depending on free
memory and its load requirements.

| Image | Bootable | Contents |
| --- | --- | --- |
| `ccpm86.img` | Yes | PC-MODE/PCTMP kernel and core commands listed below |
| `ccpmnative.img` | Yes | Native TMP kernel and the same core commands |
| `ccpmtools.img` | No | ASM86, DDT86, GENCMD, GENCCPM, CHKCPMFS, WINDOW, WMENU, PRINT, VCMODE, STOP, ERAQ, TOD, PIP, REN, RUN80, RUNZ80; CARDDECK, CLEAR, GLASS and WORDPROC SUB files |
| `ccpmext.img` | No | FM, DREDIX with HELP.EDX and LSN.EDX, PUT, GET, RDR, SYSTAT, PIP |
| `ccpmmaint.img` | Yes | PC-MODE/PCTMP kernel, DSKMAINT, DFORM, DCOPY, DCOMP, HDMAINT, INITDIR, CONFIG, FUNCTION, SETUP, STOP, TOD, PIP |
| `ccpmdev.img` | No | RASM86, LINK86, LIB86, XREF86, SID86, CBAS86, CRUN86, PBASIC, MBASIC.CMD, ASM80, HEXCOM |
| `ccpmdos.img` | No | MSMASM.EXE, MSLIB.EXE, MSLINK.EXE, EXE2BIN.EXE, MBASIC.COM |
| `ccpm86-1440.img` | Yes | 1.44MB PC-MODE/PCTMP: consolidated system, maintenance, extensions and native/DOS development tools; DOS MBASIC remains on ccpmdos.img |
| `ccpmnative-1440.img` | Yes | 1.44MB native TMP: consolidated system, maintenance, extensions and native development tools; no DOS executables |
| `ccpmdev-1440.img` | No | 1.44MB development companion: native assembler/linker/librarian/debugger and BASIC compiler tools, DOS Microsoft assembler/linker/librarian, source-built development commands and PIP; no MBASIC |

The consolidated 1.44MB images are included in `disks.zip` by root `make dist`.
They use the native FEAT-compatible CP/M layout (`cpm86-1440` in diskdefs),
not FAT. Use cpmtools with `-T raw -f cpm86-1440` directly; do not apply
`pack_floppy_order.py`. All files are in user 0; system images mark BATCH SYS.
The development companion is a data disk: boot a system image in A: and
mount it in B:. DOS tools require PC-MODE on CCP/M or CDOS. Neither
MBASIC.CMD nor MBASIC.COM is included on the development companion.

Core commands: BATCH, CHSET, DATE, ED, ERA, HELP with HELP.HLP, PCETIME,
PIP, SDIR, SET, SETDEF, SHOW, SUBMIT, SYSDISK and TYPE. REN and RUN80 are on
the tools disk for the 320 KiB PC-MODE edition and on the native and 1.44 MB system disks.
Bootable disks also contain STARTUP.0.

`make dist` places the images above and `disks.zip` containing all ten at the repository root.


Root `make` builds both kernels in one run: `kernel/sysgen/ccpm.sys` (PC-MODE)
and `kernel/sysgen/ccpm-native.sys` (native TMP). The native floppy installs its
kernel as `CCPM.SYS`, as required by the normal boot loader. Both personalities
use the same XIOS implementation and shared kernel fixes. Native XIOS disables
the PC-MODE gateway; this is a source-built alternative, not an archival binary.
Boot either system disk in A: and use the data disks in B:. DOS programs require
the PC-MODE system. Configuration utilities live on maintenance to keep both
system disks within 320 KB.

320 KB: **untwist → cpmtools `ccpm86-320` → twist**.
[Media recipes and emulator usage](media/README.md).
The full HELP is on the main disk; WINDOW and WMENU are on the tools disk.
Window layouts: `CARDDECK.SUB`, `CLEAR.SUB`, `GLASS.SUB` and `WORDPROC.SUB`.
The [media build](media/README.md) constructs the boot track from DSKMAINT’s maintained boot sector and loader.
DSKMAINT supports native 160K, 320K, 720K, 1200K and 1440K formatting, copy and verification on both PCTMP and TMP.

## Commands

Format: [cpm86-kernel](../cpm86-kernel/README.md). **3.1** = rebuildable sources; SYSDISK: byte-identical CMD plus TMP built-in.

| Tool | Purpose | Binary (`base/`) | Source (`commands/`) | BDOS 2.2 Compat. |
| --- | --- | --- | --- | :---: |
| `asm86` | 8086 assembler | — | Recompiled from CCP/M-86 3.1 and adapted | ✓ |
| `batch` | Run PC-MODE BAT command files | Original | Reverse engineered from CCP/M-86 |  |
| `cls` | Clear the terminal screen | — | TMP built-in; VT52 ESC-E |  |
| `chset` | Inspect or change CMD header flags | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `chkcpmfs` | CP/M allocation check and confirmed metadata repair | — | New shared PL/M-86 checker for CDOS, CCP/M-86 and CP/M-86 | ✓ |
| `config` | Configure serial ports | Original |  Reverse engineered from CCP/M-86 |  |
| `date` | Display or set the date | — | Recompiled from CCP/M-86 3.1 and adapted, Y2K patched |  |
| `dcomp` | Compare raw 8/9-sector CP/M/FAT floppies | — | Ported from [PC DOS 1.10](https://github.com/tsupplis/pcdos11-hacking) | ✓ |
| `dcopy` | Copy raw 8/9-sector CP/M/FAT floppies | — | Ported from [PC DOS 1.10](https://github.com/tsupplis/pcdos11-hacking) | ✓ |
| `ddt86` | Interactive machine-code debugger | — | Recompiled from CCP/M-86 3.1 and adapted | ✓ |
| `dir` | List directory contents | — | Recompiled from CCP/M-86 3.1 and adapted; command/RSP |  |
| `dform` | Command-line floppy formatter | — | New | ✓ |
| `dskmaint` | Format, verify and copy diskettes | Original | Reverse engineered from CCP/M-86 |  |
| `ed` | Line-oriented text editor | — | Recompiled from CCP/M-86 3.1 and adapted | ✓ |
| `era` / `eraq` | Erase files, optionally with confirmation | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `fm` | Full-screen file manager; CP/M users, file operations and program launch | — | Shared ANSI C implementation with CDOS; runtime capabilities, TMP/PCTMP support |  |
| `function` | Program function keys | — | Reverse engineered from CCP/M-86 |  |
| `gencmd` | Convert H86 output into CMD executables | — | Recompiled from CCP/M-86 3.1 and adapted | ✓ |
| `genccpm` | Generate and configure the system image | — | Recompiled from CCP/M-86 3.1 and adapted; flag-table fix |  |
| `gentab` | Generate disassembler opcode tables | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `get` | Feed a program's console input from a text file  | — | New; shares the `putget.lib` engine with PUT and RDR |  |
| `hdmaint` | Hard-disk maintenance | Original | Reverse engineered from CCP/M-86 |  |
| `help` / `help.hlp` | Browse indexed command help | — | Recompiled from CCP/M-86 3.1 and adapted; indexed from `help.dat` | ✓ |
| `initdir` | Enable directory date/time stamps | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `pcetime` | Synchronize time with the PCE host | External | [CPM86 Hacking Project](https://ibm.github.com/tsupplis/cpm86-hacking) |  |
| `pip` | Copy and transfer files | — | Recompiled from CDOS 4.1 and adapted |  |
| `print` | Print files using Concurrent printer services | Original | Recompiled from CCP/M-86 3.1 |  |
| `put` | Capture a program's console output into a file | — | New; shares the `putget.lib` engine with GET and RDR |  |
| `rdr` | Redirect a program's console input and output together | — | New; shares the `putget.lib` engine with PUT and GET |  |
| `ren` | Rename files | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `sdir` | Detailed, sorted directory listing | — | Recompiled from CCP/M-86 3.1 and adapted, Y2K/DPB/tail fixes |  |
| `set` | Set file and drive attributes | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `setup` | Customize IBM PC/XT XIOS settings | Original | Reverse engineered from CCP/M-86 |  |
| `show` | Display disk space and drive information | — | Recompiled from CCP/M-86 3.1 and adapted, Y2K patched |  |
| `runz80` | Run a CP/M 2.2 COM program with a software Z80 | — | Aztec C and 8086 assembly |  |
| `run80` | Run an 8080 CP/M COM on a NEC V20/V30 | — | Project command for both personalities |  |
| `setdef` | Display/change the per-console command drive list; fixed system fallback | — | New, Source-built `SETDEF.CMD`; local kernel extension |  |
| `stop` | List processes and request termination | — | Ported from the maintained CDOS reconstruction; standard CCP/M 3.1 services |  |
| `submit` | Run batch command files | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `sysdisk` | Display or change the system drive; TMP built-in and standalone tool | — | TMP built-in + standalone `SYSDISK.CMD` recompiled from CCP/M-86 3.1 and adapted; byte-identical CMD reconstruction |  |
| `systat` | Inspect processes and system resources | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `tod` | Display or set date and time | — | Recompiled from MP/M-86 2.1 and adapted, Y2K patched |  |
| `type` | Display a text file | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `window` | Control console windows from commands | Original | C rewrite; shared modules in `commands/window` |  |
| `wmenu` | Interactive console-window manager | Original | C rewrite; shared modules in `commands/window` |  |
| `vcmode` | Set virtual-console background modes | — | Recompiled from CCP/M-86 3.1 and adapted |  |
| `asm80` | 8080 assembler | — | Translated using XLT86 from CP/M-80 2.2 and adapted | ✓ |
| `hexcom` | Convert Intel HEX to COM binaries | — | HEXCOM 3.00-compatible C from [tpzasm](https://github.com/johnsonjh/tpzasm) | ✓ |
| `dredix` | Full-screen text editor | — | DREDIX C Backported from Concurrent DOS 4.1 |  |

DCOPY/DCOMP support 160/180/320/360K raw media. Nine-sector access needs the
updated XIOS; see [disk tools](commands/disk/README.md).

✓ = confirmed compatible with BDOS 2.2.

After installing WMENU, **Ctrl+Alt+0** (top row) or **Ctrl+Alt+Esc** opens its menu;
Ctrl+keypad-Plus remains available.

WINDOW and WMENU share a C implementation with CDOS 4.1 in `commands/window`.
BDOS 12 selects CCP/M's original 0..3 numbering or CDOS's 1..4 numbering.
The highlighted WMENU follows the original CCP/M interface. The default build
produces both programs, and `ccpmtools.img` installs them. See
[WINDOW/WMENU build and usage notes](commands/window/README.md) for validation.

PRINT is built from the original C sources in `commands/print` using the
historical `SQLINK.INP` module list. The tools disk, `ccpmtools.img`,
includes the rebuilt `commands/print/print.cmd`. See
[the PRINT README](commands/print/README.md) for usage and build details.

### Development binaries

`dev/` contains imported binaries; guest compatibility is not fully audited.

| Tool | Product | Version | Vendor |
| --- | --- | --- | --- |
| `rasm86.cmd` | Relocating assembler | 1.4 | Digital Research |
| `link86.cmd` | Linkage editor | 2.02 | Digital Research |
| `lib86.cmd` | Library manager | 1.3 | Digital Research |
| `xref86.cmd` | Cross-reference tool | 1.1 | Digital Research |
| `sid86.cmd` | Debugger with 286 disassembler | 2.4 | Digital Research |
| `cbas86.cmd` | CBASIC compiler | 1.4 | Digital Research |
| `crun86.cmd` | CBASIC runtime | 1.4 | Digital Research |
| `pbasic.cmd` | Personal BASIC | 1.2 | Digital Research |
| `mbasic86.cmd` | [BASIC-86 recreation](https://github.com/tsupplis/cpm86-msbasic) | 5.50 | Microsoft lineage |
| `mbas522.cmd` | BASIC-86 reference; archive only | 5.22 | Microsoft |

## Y2K utilities

| Utility | CCP/M-86 3.1 | 3.2 family | Concurrent DOS 4.1 | DOS Plus 1.2 |
| --- | --- | --- | --- | --- |
| SDIR | Fixed | Fixed | Fixed | Fixed |
| DATE | Fixed | Compliant | Compliant | Compliant |
| SHOW | Fixed | Fixed | Compliant | Compliant |
| TOD | Fixed | Fixed | Compliant | Compliant |

Fixed = replacement needed; Compliant = existing utility works.
Audit: CCP/M-86/Concurrent DOS 3.2; boot regressions: 3.1.

## Kernel and RSP patches

[Patches](patches.md): RTC startup/persistence, yellow status, adapter-aware
cursor, EGA/VGA retrace handling, console shortcuts, configured drives,
GENCCPM flag records, PIN and build corrections. CGA graphics modes 4/6 now
use kernel-controlled BIOS mode/palette calls on EGA/VGA, preserving the CGA
path and restoring text. EGA modes 0Dh/0Eh/10h, monochrome 0Fh on EGA monochrome/VGA, and VGA modes 11h/12h/13h include graphics drawing and palette services. See [api.md](api.md).
The SYSDISK B: versus C: selection with two floppies is also fixed.

## Optional display paging

TYPE and SDIR accept `[PAGE]`; DIR.RSP and DIR.CMD use `[P]`. TYPE also accepts
`[P01]` through `[P23]` for shorter pages. Paging is off by default and uses
the native pause prompt; Ctrl-C stops output. [TYPE syntax and paging details](commands/type/README.md).

## Build and checks

Build: [cpm86-crossdev](https://github.com/tsupplis/cpm86-crossdev), make,
cpmtools, Python 3, Git, tar, zip. Emulators: PCE (interactive), QEMU (checks).
The boot build requires native `h862bin` from `cpm86-cmdtools` on PATH.

| Command | Result |
| --- | --- |
| `make` | Commands, kernel/RSPs, boot sources, four images |
| `make -C commands/sysdisk check` | Byte-identical SYSDISK reconstruction |
| `make check` | SYSDISK identity, source-built boot identity, every packaged file, sizes |
| `make check-graphics` | Assembled graphics guards and adapter gates; PCE VGA/EGA/CGA, EGA monochrome and Hercules checks: pixels, palettes, graphics text/TTY and restoration |
| `make check-hercules` | Native and DOS Hercules graphics, text/cursor/scrolling, exit restoration and plain-MDA rejection |
| `make check-text40` | Booted 40-column text tests on CGA/EGA/VGA: cursor, wrapping, scrolling and restoration |
| `make check-qemu` | Boot, RTC, status, switching, HELP, SDIR, SYSDISK, SETDEF, DREDIX, windows |
| `make check-paging` | TYPE, SDIR, DIR.RSP and DIR.CMD paging, resume, Ctrl-C and default-off |
| `make test` | Launch PCE |
| `make dist` | `y2k-dist.zip`, `disks.zip` and the ten disk images at the repository root |
| `make source-dist` | Sources and reference/vendor inputs; no ignored outputs |

[Source pedigree](http://www.cpm.z80.de) · [License correspondence](LICENSE.md).

---

## Companion projects

| Project | Description |
|---------|-------------|
| [cpm86-kernel](https://github.com/tsupplis/cpm86-kernel)     | CP/M-86 1.1 distribution rebuilt from patched and reconstituted sources |
| [ccpm86-kernel](https://github.com/tsupplis/ccpm86-kernel)         | CCP/M-86 3.1 distribution rebuilt from patched and reconstituted sources |
| [cdos41-kernel](https://github.com/tsupplis/cdos41-kernel)         | Concurrent DOS 4.1 distribution rebuilt from patched and reconstituted sources |
| [cpm86-crossdev](https://github.com/tsupplis/cpm86-crossdev) | Unix CP/M-86 cross development project (compilers, emulation and tools) |
| [cpm86-hacking](https://github.com/tsupplis/cpm86-hacking)   | CP/M-86 miscellaneous tools and PCE emulator helpers |
| [cpm86-cmdtools](https://github.com/tsupplis/cpm86-cmdtools) | CP/M-86 `.cmd` file manipulation tools |
| [cpm86-ports](https://github.com/tsupplis/cpm86-ports)       | CP/M-86 application ports in C and assembler |
| [cpm86-vi](https://github.com/tsupplis/cpm86-vi)             | STevie vi port for CP/M-86 and PC-DOS |
| [cpm86-msbasic](https://github.com/tsupplis/cpm86-msbasic)   | A recreaction of msbasic-86 for CP/M-86 and PC-DOS 1.1 from gwbasic sources |
| [cpm86-menu](https://github.com/tsupplis/cpm86-menu)   | A submit replacement and a menu system for submit orchestration for CP/M-86 1.1 |
| [cpm86-make](https://github.com/tsupplis/cpm86-make)   | A simple submit based make tool for CP/M-86 |
| [pcdos11-hacking](https://github.com/tsupplis/pcdos11-hacking) | PC-DOS 1.1 distribution, tools and notes |

---

## License

CP/M-derived material is covered by the [CP/M license](LICENSE.md); other material uses the [MIT license](LICENSE-bis.md), unless specified otherwise in a subdirectory.

### XIOS build

XIOS is one loaded component assembled from three maintained modules in
`kernel/con/xios/`: `core.a86`, `console.a86` and `devices.a86`, each including maintained functional
`.lib` files, with explicit
imports/exports and shared declarations. RASM86 builds three objects; LINK86
combines them into the existing single-segment XIOS format. The other kernel
components and their interfaces are unchanged.

`make -C kernel/con xios.con xiosnat.con` builds PC-MODE and native-only
flavours from the same sources. `pcmode.lib` retains the PC-MODE and enhanced
keyboard settings. The build checks fixed system/header offsets and entry
jumps before publishing either component. See `kernel/con/xios/README.md`.

DATE and TOD interpret two-digit years as 1980–2079 (`00–79`: 20xx; `80–99`: 19xx).
