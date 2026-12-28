# Building CCP/M-86

Run `make` from the repository root to build both kernel variants and ten
disk images in `media/`. Use `make kernel` if you only need the commands,
kernels and private boot disks. Use `make dist` for the release archives.

## Root targets

The [root Makefile](Makefile) orders the component builds. Each row gives
the prerequisites built by that target and where to find the result.

| Target | Build order | Outputs |
| --- | --- | --- |
| `make commands` | Visit the 44 directories in [SUBDIRS](commands/Makefile) in order | Commands and supporting files in their individual directories, including `help.hlp`, `bootsect.bin` and `loader.bin` |
| `make kernel` | `commands` → CON → RSP1 → RSP2 → RSP3 → SYSGEN → private disks | `kernel/sysgen/ccpm.sys`, `kernel/sysgen/ccpm-native.sys` and five files under `kernel/tests/work/` |
| `make`, `make all`, `make media` | `commands` and `kernel` → media | `media/boottrack.bin`, two blank templates and ten [release images](media/README.md) |
| `make dist` | `all` → copy images → assemble archives | Ten images, `disks.zip` and `y2k-dist.zip` at the repository root |
| `make source-dist` | List existing tracked and non-ignored untracked files with Git, then archive them | `dist/source-files.txt` and `dist/ccpm86-source.tar.gz` |
| `make test` | `commands` → kernel build and tests → command tests → integration tests | Test results on the terminal. The kernel retains the private disks. |
| `make clean` | Clean integration tests, the command build list, kernel and media, then root outputs | Removes generated files owned by those targets, including the root disk copies, archives and `dist/` |

The binary distribution contains two archives. `disks.zip` contains the ten
images and `LICENSE.md`. `y2k-dist.zip` contains SDIR, TOD, DATE, SHOW and
`LICENSE.md`. The source archive is a separate target and includes local
non-ignored files even if they have not been committed.

## Project structure

| Path | Responsibility |
| --- | --- |
| [commands/](commands/Makefile) | One directory per command or related set of commands. Each owns its sources, intermediates and outputs. |
| [kernel/con/](kernel/con/Makefile) | Kernel modules, including PC-MODE and native variants of SUP and XIOS. |
| [kernel/rsp1/](kernel/rsp1/Makefile) | PIN, VOUT, SERIN, SEROUT and the native TMP command processor. |
| [kernel/rsp2/](kernel/rsp2/Makefile) | ABORT, CLOCK, DIR and ECHO resident system processes. |
| [kernel/rsp3/](kernel/rsp3/Makefile) | The PC-MODE command processor PCTMP. |
| [kernel/sysgen/](kernel/sysgen/Makefile) | Stages the selected CON and RSP modules and runs GENCCPM for each personality. |
| [media/](media/Makefile) | Release image recipes, `startup.0`, disk definitions, PCE configuration and ROMs. |
| [tools/](tools/README.md) | Local packaging utilities for disk geometry, boot tracks and sector order. |
| `base/`, `dev/` | Supplied files. Media selects original utilities, sample submissions and development tools from these directories. |
| [tests/](tests/Makefile) | Integration tests and shared inputs. The 8080 compatibility tests live in [tests/816/](tests/816/README.md). |
| `<component>/tests/` | Local test sources and expected results. Generated test files go in `tests/work/` under the same component. |
| `doc/`, `images/` | Reference manuals and project illustrations. |

## Host dependencies

Make the tools available on `PATH` before building. The individual
Makefiles specify the executable names and flags.

| Use | Dependencies |
| --- | --- |
| Commands and kernel | Make, Unix utilities, `unix2dos` and the [cpm86-crossdev](https://github.com/tsupplis/cpm86-crossdev) toolchain. Recipes use CP/M-86 and PC development tools, Intel ASM86 and PL/M-86, Digital Research PL/I, Aztec C and `emu2`. |
| Boot stages | Native `h862bin` from `cpm86-cmdtools` and `bin2asm` |
| Kernel disks and release media | Python 3 for the local packaging tools and cpmtools for formatting, copying files and setting attributes |
| Archives | `zip` for binary distributions. Git and `tar` for the source distribution. |
| Tests | Depending on the suite, a host C compiler, `nm`, NASM, Python 3, `emu2` and PCE (`pce-ibmpc`). NASM and PCE are test dependencies only. |

## Component dependencies

A local invocation such as `make -C commands/genccpm` builds that component.
Use a root target to prepare its downstream consumers. For example, after
changing GENCCPM, `make kernel` regenerates both systems and `make media`
also updates the affected distribution disks.

| Producer | Published input | Consumer and purpose |
| --- | --- | --- |
| [HELP](commands/help/Makefile) | `help.cmd` | [HELPHLP](commands/helphlp/Makefile) runs HELP under emu2 to index `help.dat` into `help.hlp`. |
| [DSKMAINT](commands/dskmaint/Makefile) | `bootsect.bin`, `loader.bin` | [DFORM](commands/dform/Makefile) converts them to assembler includes. Kernel and media use them to populate disk boot tracks. |
| [GENDEF](commands/gendef/Makefile) | `gendef.cmd` | CON runs it under emu2 to convert `xios/pcdisks.def` into `xios/pcdisks.lib`. |
| [GENCCPM](commands/genccpm/Makefile) | `genccpm.cmd` | SYSGEN runs it under emu2 with the selected modules and input script. |
| [SYSGEN](kernel/sysgen/Makefile) | `ccpm.sys`, `ccpm-native.sys` | The [kernel](kernel/Makefile) creates private boot disks. Media installs the selected kernel as `CCPM.SYS` on bootable release disks. |

Four local rules can call another component directly. HELPHLP can request
a missing HELP executable, DFORM and media can refresh the DSKMAINT boot
files, and CON can refresh GENDEF. GENDEF and the alternative PL/I INITDIR
are outside the normal command list. Clean their local outputs separately
with `make -C commands/gendef clean` and `make -C commands/initdir.pli clean`.

### Kernel variants

[CON](kernel/con/Makefile) assembles the [XIOS](kernel/con/xios/README.md)
core, console and devices in separate work directories for each variant.
LINK86 combines the three objects into one loaded segment. To build just
these modules, run `make -C kernel/con xios.con xiosnat.con`.

GENCCPM discovers RSP files in its working directory. SYSGEN stages the
native set under `kernel/sysgen/native/` to keep the two command processors
separate. Both use BDOS, CIO, MEM, RTM, SYSDAT and the common RSPs.

| Personality | Selected modules | Input script | Output in `kernel/sysgen/` |
| --- | --- | --- | --- |
| PC-MODE | `sup.con`, `xios.con`, `pctmp.rsp` | `genccpm.in` | `ccpm.sys` |
| Native | `supnat.con` and `xiosnat.con` staged as `sup.con` and `xios.con`, plus `tmp.rsp` | `genccpm-native.in` | `ccpm-native.sys` |

### Disk images

The kernel and release builds use the same boot stages and `media/diskdefs`.
They assemble their disks independently. The kernel writes the 320 KiB
logical template `blank.raw` and its physical copy `blank.img` under
`kernel/tests/work/`. It installs one system per copy and converts the
result to physical sector order as `os.img` (PC-MODE) or `os-native.img` (native).
The fifth file, `pce.cfg`, keeps the machine and ROM settings from
`media/ccpm86.cfg` and maps drives A and B to the suite's writable copies
`os.img` and `data.img`.

The media build populates its own 320 KiB and 1,440 KiB templates using the
payload lists in [media/Makefile](media/Makefile). Production commands,
kernels and release images have no prerequisites on test results or private
test disks.

## Test targets

Run `make test` from a clean checkout for the kernel, commands and
integration suites. The root prepares their build inputs. For a standalone
suite that boots PCE, run `make kernel` first. The firmware and configuration
stay in `media/`. The suite writes only to private copies of the kernel disks.

The shared FM, INITDIR, CHKCPMFS, RUNZ80 and WINDOW Makefiles require
`kernel/tests/work/os.img` and also run against `os-native.img` when present.
They use only those two names. The project supplies expected guest text in
`tests/banner.txt` and `tests/help.txt`. STOP and PL/I INITDIR follow the
same image selection. BATCH exercises PC-MODE. DSKMAINT prepares disposable
disks in each geometry from the corresponding system file.

Root `make test` runs RUN80 on 8088, V20 and V30 with both `os.img` and
`os-native.img`. The [816 rules](tests/816/run80.mk) select the six cases.
The [PCE runner](tests/816/test_pce.py) uses the kernel's `pce.cfg` and a
private disk pair under `tests/work/` for each case. The 8088 checks the
unsupported-CPU diagnostic. The NEC processors execute 8080 programs.
The [guest checks](tests/816/test_816_native.py) use the built RUN80,
SETDEF and DATE commands and the kernel symbol files. The optional
instrumented kernel and physical disk preparation are described in the
[816 notes](tests/816/README.md).

| Target | Scope and prerequisites |
| --- | --- |
| `make -C kernel test` | Builds the kernel from prepared command inputs and checks CON, the three RSP directories, SYSGEN and disk sizes. |
| `make -C commands test` | Tests the 44 command build directories plus GENDEF and the PL/I INITDIR variant. Live tests need the kernel disks. |
| `make -C commands/genccpm test` | Uses emu2 to check the missing-module report and verify that no system is generated. |
| `make -C commands/fm test` | Builds the host tests, checks module dependencies and runs file operations in PCE. |
| `make -C media test` | After `make`, verifies the ten release images and boots selected packaged systems in PCE. This suite is separate from root `make test`. |

Each component exposes one `test` target. If it has a nested
`tests/Makefile`, the parent invokes the fixture build, `test` and `clean`
in that order and propagates failures. The root integration suite follows
the same convention. Only the kernel owns the reusable boot disks.

### Shared integration rules

The [integration Makefile](tests/Makefile) supplies the fixture lists,
guest messages and case selections to [integration.mk](tests/integration.mk).
The shared rules run the XIOS unit checks under emu2 before the live
graphics cases. PCE uses the kernel configuration and a separate writable
disk pair for each run. Make compares the physical disks after DCOPY and
DCOMP and checks the files saved by WMENU.

| Group | CCP/M-86 inputs and coverage |
| --- | --- |
| Graphics | Six adapters, three DOS and three native 40-column cases, and two native Hercules cases |
| EXE loading | H00–H17 in six batches with the PC-MODE rejection message and a COM recovery check per batch |
| WMENU | Zero-based window numbering, both boot images, menu editing and snapshot replacement |
| Disk commands | Nine-sector physical copies of a CP/M disk with patterned extra sectors |

The command Makefile keeps the production build ordered. Its `test`
target schedules one suite per directory, including GENDEF and PL/I INITDIR.
The default is serial. Parallel jobs each start their own emulators.

The root records checksums of the built commands, kernel files and private
disks before running command and integration tests. A changed or missing
file fails the suite and the comparison shows its path. The temporary
lists are removed with the integration work directory.
