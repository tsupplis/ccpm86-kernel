# Building and testing

## Build and checks

The build uses [cpm86-crossdev](https://github.com/tsupplis/cpm86-crossdev),
make, cpmtools, Python 3, Git, tar and zip. PCE runs interactive sessions and live tests.
The boot build requires native `h862bin` from `cpm86-cmdtools` on PATH.

NASM is allowed for test fixtures. Some suites reached by `make test`
require it. Production builds and release packaging must remain independent
of NASM and its outputs.

| Command | Result |
| --- | --- |
| `make` | Commands, kernel/RSPs, boot sources, ten images |
| `make test` | Build commands, then run kernel, command and integration suites. No distribution build. |
| `make -C kernel test` | Build both kernels and private test disks, check CON, RSPs and system images |
| `make -C commands test` | Visit all 46 command components once, stopping on failure |
| `make -C commands/genccpm test` | Exercise the current GENCCPM under emu2 and compare the missing-module report |
| `make -C commands/fm test` | Run 18 host programs, the dependency check and the PCE file operations |
| `make -C media test` | Verify the ten release disks and boot the packaged systems |
| `make dist` | `y2k-dist.zip`, `disks.zip` and the ten disk images at the repository root |
| `make source-dist` | Sources and reference/vendor inputs excluding ignored outputs |

### Where the old checks run

The root orders the suites. [Kernel](kernel/Makefile) and
[commands](commands/Makefile) dispatch to their components.
[Integration](tests/Makefile) runs cross-component cases.
[Media](media/Makefile) runs separately because only release tests need
the packaged disks. Use `make kernel` before running a standalone live
test in a clean tree. Single-command emu2 checks need no guest disk.

| Former root target | Owner and coverage |
| --- | --- |
| `check` | Kernel CON and SYSGEN, DISK, HELPHLP, BATCH, CHKCPMFS, FM, XIOS and graphics. Release payloads moved to media. |
| `check-pce` | Media runs boot, clock, status, console, command search and editor cases. |
| `check-con`, `check-rsp` | Integration runs both kernel personalities via `test_con.py` and `test_rsp.py`. |
| `check-paging` | Integration runs `test_paging.py`. |
| `check-wmenu`, `check-window` | WINDOW owns host and GLASS fixtures. Integration runs WMENU on both kernels. |
| `check-batch-live` | BATCH tests the built command on private disks. |
| `check-exe` | Integration runs the EXE header and loader boundary cases. |
| `check-graphics`, `check-text40`, `check-hercules` | Integration selects each graphics adapter and mode once. |
| `check-disk`, `check-disk-live` | DISK runs the unit cases. Integration runs live disk commands. |
| `check-options` | Integration runs option combinations. |
| `check-stop`, `check-stop-live` | STOP runs the simulated BDOS cases and cross-console PCE scenario. |
| `check-hd-capacity` | HDMAINT tests arithmetic. Integration exercises the linked kernel routines. |
| `chkcpmfs-live-images` | Retired. CHKCPMFS builds private fixtures directly. |

### XIOS build

RASM86 assembles `core.a86`, `console.a86` and `devices.a86` under
[`kernel/con/xios/`](kernel/con/xios/README.md). Each module includes its
functional libraries, interface and shared declarations. LINK86 combines
the three objects into a single loaded segment.

`make -C kernel/con xios.con xiosnat.con` builds PC-MODE and native-only
flavours from the same sources. `pcmode.lib` retains the PC-MODE and enhanced
keyboard settings. After the build, `make -C kernel/con test` verifies
the published files, fixed offsets and entry jumps for both variants.

## Test migration plan

The targets above are the public interface. The plan below also records
remaining work, including moving orchestration out of legacy Python drivers.

- [Interface](#one-test-target-per-makefile) and [emulator selection](#choosing-how-to-test)
- [Directory layout and Makefile examples](#test-files-and-cleanup)
- [Execution and Python limits](#make-owns-execution)
- [Building the kernel test disks](#ccpm-86-kernel-test-disks)
- [Findings T01–T12 and migration order](#migration-order-and-acceptance-criteria)
- [Porting checklist](#adapting-the-plan-to-another-project)

### One test target per Makefile

Each Makefile exposes exactly one testing target, `test`, declared phony.
Keep ordinary build targets and `clean`. Select a component by directory.
Keep test cases, emulators and kernel variants inside that component's test
recipe. Retire the separate `check`, `check-*` and `test-*` entry points as
their coverage moves. A manual emulator session is a separate activity.

| Invocation | What it owns |
| --- | --- |
| `make test` | Order the required production builds, then run kernel, command and cross-component tests once each. No distribution build. |
| `make -C kernel test` | Verify kernel modules, system images and guest behaviour on the applicable personalities. |
| `make -C commands test` | Invoke each participating command's local `test` once. |
| `make -C commands/ver test` | Build and test the local VER command. The same convention applies to each command. |
| `make -C media test` | Independently verify the packaged release disks and their release-specific boot behaviour after packaging. |

The root orders builds. A component consumes already built public inputs
through explicit, overridable paths. It never invokes a sibling build to
prepare a test. If a standalone invocation needs a missing kernel image,
identify the missing path and the owning build. An emu2-only command needs
neither a kernel image nor PCE.

The root `test` must not depend on root `all`, which builds the distribution.
Command and kernel tests may read the ROMs, configuration and disk definitions in `media/`. They must work with all release disk images absent.
Neither test results nor test disks are inputs to production binaries or
release images. Keep production prerequisites, such as the DDT86 bootstrap
table consistency check, in the build.

### Choosing how to test

Choose the environment for each observable behaviour before running it.

| Behaviour under test | Method | Examples |
| --- | --- | --- |
| File identity, layout, flags or generated text | Compare with an independent reference using standard utilities or an existing format-aware tool. | GENCMD self-reproduction, group sizes, assembly output |
| Behaviour emu2 can exercise | Run the built program or a compiled fixture directly under emu2. Supply explicit inputs, CPU and TPA limits where relevant. | CHSET I/O errors, command parsing, output files, memory boundaries |
| Behaviour requiring a running kernel or emulated hardware | Use PCE with a private copy of the selected kernel image. Record why emu2 cannot exercise the behaviour. | TMP versus PCTMP, cross-console STOP, disk controllers, video adapters, OS file search |

An emu2 failure fails that case. Never retry under PCE to obtain a pass.
Use both only for distinct assertions. For example, emu2 can exercise VER's
output formatting. Only the booted guest can establish which CCP/M personality
started. Preserve negative cases and tests of the limits on either side of a
boundary. State whether each allocation is in bytes, KiB or 16-byte paragraphs.

### Test files and cleanup

Keep every test-specific input and generated test artefact below the owning
Makefile's `tests/` directory. Every Python test, helper and fixture builder
uses the prefix `test_`. The root test checks both naming and target layout
before dispatching to the suites. Production binaries stay in their build locations.

| Relative path | Contents | Lifetime |
| --- | --- | --- |
| `tests/` | Test sources, input scripts, fixed fixtures, expected results and optional Makefile | Maintained and versioned |
| `tests/work/` | Generated objects, drivers, command output, comparisons, logs and private writable disk copies | Ignored by Git and cleaned by the owner |
| `kernel/tests/work/` | Kernel-built boot images and the empty disk template | Reusable until the kernel is rebuilt or cleaned |
| Root `tests/` | Cross-component integration cases and shared test inputs only | Same ownership rules as a component |

Use 8.3 filenames for DOS and CP/M sources and guest files. Give concurrent
cases distinct work paths. Run tools that create implicit files from the
appropriate work directory or direct every output there. Leave no generated
files beside production sources, in `tools/`, or in an unrelated temporary
directory. A case must never write to a shared boot image.

For a simple test, put the commands directly in the component Makefile.
If fixtures need their own build rules, add `tests/Makefile`. Its default
target builds local fixtures, `test` runs and verifies them, and `clean`
removes only the files it generated. The parent invokes those three steps
in order. This example applies to a component whose `all` builds only its
production outputs.

```make
.PHONY: test
test: all
	@result=0; \
	$(MAKE) -C tests && $(MAKE) -C tests test || result=$$?; \
	$(MAKE) -C tests clean || exit 1; \
	exit $$result
```

The parent skips execution if fixture compilation fails. Cleanup runs on
success and on ordinary build or test failure. A failed cleanup also fails
the target. Print the failing case, input path, expected result and observed
result before cleaning. Parent `clean` also removes leftovers from interrupted
runs. Only kernel `clean` removes the reusable boot images.

For example, `commands/chset/tests/Makefile` builds an I/O
driver and checks its exact success message. Capturing the output separately
preserves emu2's exit status. The parent supplies its production `function.o`
and the maintained driver source is `tests/iochk.c`.

```make
CC = aztec43_acc
EMU2 ?= emu2

.PHONY: all test clean
.DELETE_ON_ERROR:
all: work/iochk.cmd

work/iochk.o: iochk.c ../cpmfunc.h ../portab.h Makefile
	mkdir -p work
	cd .. && $(CC) -target=cpm86 -Ospeed -squeeze -I. -c -o tests/$@ tests/$<

work/iochk.cmd: work/iochk.o ../function.o
	cd .. && $(CC) -target=cpm86 -o tests/$@ tests/$< function.o

test: all
	cd work && $(EMU2) iochk.cmd > result.out
	tr -d '\r' < work/result.out | grep -Fx 'CHSET I/O checks passed' || \
	    { cat work/result.out; exit 1; }

clean:
	$(RM) work/iochk.cmd work/iochk.o work/result.out
```

The Aztec driver rejects `-I..` from within `tests/`. For this component,
invoke the compiler and linker from the command directory with explicit
outputs under `tests/work/`. The example illustrates file ownership and
the test lifecycle. Preserve the compiler diagnostic checks from the
[CHSET build](commands/chset/Makefile) when migrating the component.

### Make owns execution

Keep each build, emulator invocation and comparison visible in Make. Prefer
existing `pcdev_*`, CP/M cross-development tools and standard Unix utilities.
Keep recipes under ten commands by naming real intermediate files. Avoid
platform-specific options, awk, embedded scripts and shell test runners.
Check both the exit status and diagnostics of tools that can report an error
while returning success.

Keep working NASM fixtures. Invoke NASM directly from the owning Makefile
with explicit source files, includes, flags and output paths. Keep maintained
assembly under `tests/` and generated sources and binaries under `tests/work/`.

Python is limited to two narrowly defined operations when existing tools
cannot do the job simply.

1. Generate a specific test artefact from named inputs, such as a special
   binary fixture or a disk track-order conversion.
2. Launch one PCE instance with explicitly supplied configuration and images
   when direct invocation is insufficient.

Make selects the cases and variants, orders the steps, invokes the compiler,
linker and emulator, compares results, propagates failures and cleans up.
Python must never take over those responsibilities, infer the project by
searching for configuration files, drive a suite, retry cases or decide
pass/fail. Do not move orchestration to another scripting language.

Keep expected results independent of the program under test. A fixture
generator may reject malformed input. It cannot generate its own expected
answer from the current program output. For complex behaviours, a compiled
guest fixture can exercise an interface and return a specific result for
Make to check.

### CCP/M-86 kernel test disks

The **normal kernel build** creates both 320 KiB test images after SYSGEN.
It does so before any test runs, without a separate image-building test
target. The root first supplies the public GENCCPM and DSKMAINT outputs.
The [kernel build](kernel/Makefile) owns the images and their cleanup.

| Input | Generated output | Guest contents |
| --- | --- | --- |
| `commands/dskmaint/bootsect.bin`, `commands/dskmaint/loader.bin`, 320 KiB geometry | `kernel/tests/work/blank.raw` | Empty logical disk with boot track |
| `blank.raw` and `kernel/sysgen/ccpm.sys` | `kernel/tests/work/pc.img` | PC-MODE kernel as `0:CCPM.SYS` |
| `blank.raw` and `kernel/sysgen/ccpm-native.sys` | `kernel/tests/work/native.img` | Native TMP kernel as `0:CCPM.SYS` |

1. Build the empty template with [pack_floppy_320.py](tools/pack_floppy_320.py)
   using the two boot stages and the `ccpm86-320` format.
2. Copy the template separately for each kernel. Use `cpmcp` to install the
   chosen SYS file as `0:CCPM.SYS`, the name the [loader](commands/dskmaint/loader.a86)
   searches for. Both shells reach the prompt without `STARTUP.0` or DATE.
3. Use [pack_floppy_order.py](tools/pack_floppy_order.py) to convert each
   populated logical image to physical order once. Do all cpmtools file
   operations on logical copies for this geometry.
4. Declare the boot files, geometry, tools including [pack_media.py](tools/pack_media.py),
   Makefile and corresponding SYS file as prerequisites of the outputs they
   affect. Changing one kernel must leave the other image alone.

For a live case, copy the chosen image to A: in the component's work area.
Start B: from a private copy of the empty template, add the current command
and named data, then convert it to physical order. If a case needs a system
attribute, another drive or a command on A:, declare that exception locally.
Read back the installed command and compare it with the build output.
Check any permitted final record padding explicitly. A matching prefix
alone is insufficient.

Use a test-only PCE configuration with no release disk entries. Keep the shared firmware in `media/rom/`, geometry in `media/diskdefs` and the machine configuration in `media/ccpm86.cfg`. Attach private copies of the test disks.

For example, PCE can attach private images directly. This command runs from
the case work directory with `ROMDIR` set to the firmware directory and a
machine-only `xt.cfg` in the parent directory.

```sh
pce-ibmpc -c ../xt.cfg -d "$ROMDIR" -t null -g vga \
    -I 'disk { drive=0 type="auto" file="pc.img" optional=0 }' \
    -I 'disk { drive=1 type="auto" file="data.img" optional=0 }'
```

This only starts the monitor and attaches the disks. A live test must
separately establish startup, the expected guest banner and prompt, input
delivery, program output, completion, clean emulator exit and any persisted
disk changes. Bound each wait and report which stage failed. Fixed cycle
delays alone cannot establish readiness. Synchronized interaction remains
an open migration item where direct PCE controls are insufficient.

### Migration order and acceptance criteria

The IDs below refer to the original CCP/M-86 findings. The [entry point
map](#where-the-old-checks-run) lists the current owners.

| ID | Current implementation and limits |
| --- | --- |
| T01, T02, T07 | The root dispatches to kernel, commands and integration without release images. The separate media suite runs unattended. |
| T03 | STOP and RUNZ80 install the local command on a private disk and compare the extracted file with the production CMD. |
| T04, T05 | Live command cases use private disks. WMENU supplies its own SYS entry. ROMs, disk definitions and configuration remain under `media/`. Some drivers still resolve these paths internally. |
| T06 | **Open.** Python still selects cases, invokes tools including NASM and checks results in legacy drivers. Move each case into its owning Makefile with the same inputs and assertions. |
| T08 | **Partial.** BATCH and DSKMAINT run guest cases. CONFIG, FUNCTION, SETUP and SYSDISK check CMD group layout locally. The historical BATCH byte comparison is still missing. |
| T09, T10 | SYSGEN rejects a truncated image even with optimized Python. Media rejects an extra 128-byte record and invalid final-record padding. |
| T11 | The boot driver no longer invokes Make. The [integration Makefile](tests/Makefile) builds the CON fixtures and prepares their disk. |
| T12 | **Open.** Fixed-cycle input remains in interactive cases including BATCH and graphics. A final screen comparison alone cannot establish when the guest accepted a key. |

#### Original findings and verification criteria

| ID | Original finding | Required change and proof |
| --- | --- | --- |
| T01 | 15 of 18 root `check*` targets request `all`, which packages ten images. | Separate the [root test graph](Makefile) from packaging. Run with release `.img` files absent in a disposable checkout. |
| T02 | DISK live, options, graphics, text40 and Hercules read `ccpm86base.img`. Only paging requests its creation. | Use declared kernel fixtures. Each case must work when run first after a clean build. |
| T03 | [STOP](commands/stop/tests/test_live.py) and [RUNZ80](commands/runz80/tests/test_runz80_guest.py) can use previously packaged commands. | Install the exact current binary. Verify the installed bytes and prove that a missing or substituted binary fails. |
| T04 | [INITDIR](commands/initdir/tests/test_check.py) and [WMENU](tests/test_ccpm86_wmenu.py) delete HELP.HLP to make room. [BATCH](commands/batch/tests/test_batch.py) replaces a packaged copy. | Populate only the private files and attributes required by each case. |
| T05 | [FM](commands/fm/Makefile), [DSKMAINT](commands/dskmaint/tests/test_live.py) and [CHKCPMFS](commands/chkcpmfs/Makefile) still depend on media assets or invoke packaging. | Pass the kernel disk, disk definitions, firmware and test configuration explicitly. Remove calls back into the root media build. |
| T06 | Python drivers hide 21 NASM invocations in 17 files, including [DISK](commands/disk/tests/test_disk_commands.py), [XIOS](tests/test_disk_xios_unit.py) and [graphics](tests/test_graphics_unit.py). | Move assembly into explicit Make rules. Retain the NASM fixtures and verify equivalent fixture bytes and scenario coverage. |
| T07 | DISK runs twice in the root check. Kernel lacks an aggregate check. The media check starts an interactive session. | Assign each assertion to one owner. Trace a dry run and confirm each case runs once and finishes unattended. |
| T08 | BATCH, CONFIG, DSKMAINT, FUNCTION, SETUP and SYSDISK only build prerequisites on their normal check path. | Give each a meaningful assertion. For [BATCH](commands/batch/README.md), verify the documented byte differences as well as unchanged regions. An unexpected byte must fail. |
| T09 | [SYSGEN verification](kernel/sysgen/tests/test_sysgen.py) accepted a 128-byte truncated image under optimized Python. | Use an explicit failure path. Check both good kernels and reject the truncated image with the offending path. |
| T10 | The [320 KiB comparison](media/Makefile) accepted DATE.CMD with an extra 128-byte record starting with 7Fh. | In media tests, verify expected length, complete payload and permitted record padding. Reject the extra record. |
| T11 | [Boot tests](tests/test_ccpm86_boot.py) invoke Make for WINDOW. [CON](tests/test_con.py) invokes ASM86 and GENCMD in Python. | Declare fixture sources, objects and executables in the owner's Makefile. Removing a prerequisite must rebuild or fail clearly. |
| T12 | BATCH and [graphics](tests/test_ccpm86_graphics.py) inject keys after fixed cycle counts. | Verify readiness and input separately. Demonstrate distinct failures for a missing prompt, lost input, wrong result and timeout. |

Migrate in small, verifiable steps.

1. **Establish the baseline.** Inventory every case, including optional and
   standalone tests. The review found 46 command Makefiles. Of the 44 in
   [commands/Makefile](commands/Makefile), six checks only build, 22 only
   invoke cmdinfo after building, and 16 perform additional checks. Account
   separately for GENDEF and the PL/I INITDIR variant. Inspection of a CMD
   header alone does not demonstrate command behaviour.
2. **Prove the local pattern.** Migrate CHSET and a direct emu2 command first.
   Force a compilation failure and an execution failure. Both must reach
   the parent Makefile, name the failed step and leave no disposable products.
3. **Prove the kernel fixtures.** Build from clean outputs, repeat unchanged,
   then change only one kernel. Verify file contents and boot both variants.
   Run VER with and without the command present on B:.
4. **Migrate command and integration tests.** Move one owner at a time.
   Preserve coverage before removing old targets, test scripts and obsolete
   ignores. Keep release-specific assertions in the media component.
5. **Verify the completed migration.** Run each affected component, then the
   aggregate suite from clean and incremental builds. Verify that the normal
   build still works before tests. Compare production commands, kernel
   components, system files and release images against the pre-migration
   baseline. Any byte difference blocks the migration. Report
   pass, fail and untested counts by component and variant. A timeout or
   a missing required tool or input must fail with a diagnostic.

### What the CCP/M-86 trials established

| Trial | Observed result | Limit |
| --- | --- | --- |
| CHSET nested Makefiles | The emu2 I/O test passed. Forced compiler failure, emulator failure and missing success output each failed the parent. All four runs cleaned their outputs. | Used the existing production object in a temporary component copy. |
| Kernel image build | Both 327680-byte disks matched the booted trial images byte for byte. An unchanged build did no work. Touching only the native SYS rebuilt only its disk. | Started from built SYSGEN and DSKMAINT outputs. |
| VER on an 8088 with 640 KiB in PCE | Both personalities booted and ran `B:VER.CMD`, reported CCP/M-86 and BDOS 3.1, then returned to `A>`. Both rejected an empty B: with “Command not found”. | Used staged firmware and a temporary Python monitor driver. The driver is outside the proposed Python policy. |
| Direct PCE launch | The emulator mounted the requested A: and B: images for both variants and exited cleanly on monitor quit. | Proves drive selection only. The automated guest interaction still needs migration. |

### Adapting the plan to another project

Reuse the test interface, ownership rules, emulator selection and failure
criteria. Fill in the project-specific inputs below before porting a suite.
Do not assume another OS uses CCP/M's loader, disk order or command format.

| Record for each project | CCP/M-86 example |
| --- | --- |
| Kernel owner, publicly built files and guest boot names | SYSGEN produces two SYS files. Both boot as `CCPM.SYS`. |
| Boot stages, geometry, directory rules and track order | DSKMAINT boot sector and loader, 320 KiB, logical cpmtools order converted to physical order |
| Supported processors, personalities and observable readiness | 8088 trial, PC-MODE and native TMP banners followed by `A>` |
| Program format, direct emulator and reasons for full machine tests | CMD under emu2, PCE for the running kernel, controller or display |
| Immutable inputs, writable copies and expected persistent changes | Private A: and B: disks, exact command binary, explicit file and attribute changes |
| Existing cross-project ownership | The workspace `../check_shared_commands` compares entire selected command trees, including their tests. |

For a shared command, keep the same local Makefile, fixtures and tests in
each participating project. Pass project-specific choices explicitly through
the owning Makefile. Verify the shared trees with the workspace checker
after migration. Each checkout must build and test independently without
reading, building or importing files from another checkout.
