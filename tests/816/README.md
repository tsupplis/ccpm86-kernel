# RUN80 and CP/M-80 regression

Root `make test` runs the [shared processor rules](run80.mk) on the
PC-MODE and native kernel images. Each runs on 8088, V20 and V30.
The [PCE runner](test_pce.py) uses disposable copies of both drives.
Use a PCE build with NEC 8080 support.

## Standalone and hardware checks

For individual native cases or physical test disks, run `make kernel` first.
The following examples use the same guest checks as the Make rules.

```sh
python3 -B tests/816/test_816_native.py --pce /path/to/pce-ibmpc --cpu v20 --hardware-media
python3 -B tests/816/test_816_native.py --pce /path/to/pce-ibmpc --cpu v30
python3 -B tests/816/test_816_native.py --pce /path/to/pce-ibmpc --cpu 8088
```

The V20/V30 runs boot a private native kernel image with RUN80 and SETDEF. They exercise explicit and
bare COM lookup, CMD precedence, empty and oversized files, the command tail
and both default FCBs through direct launch and BDOS 47 CHAIN. With a guest
blocked on console 0, two copies of MEMHOLD reserve 160 KiB each on consoles
1 and 3. This stays below the 256 KiB per-process limit and leaves room on
the packaged images for CHAIN80 or RUN80 on console 2, but too little for
another guest. The test releases both holders and retries the failed launch.
The same run checks preemption, ABORT and independent file contents in two
user areas. Supply `--vtl2 /path/to/vtl2.com` to run a real interpreter too.
The 8088 run checks the unsupported-CPU diagnostic and return to TMP.
Each run checks both the XIOS equipment screen and the shell product title.
Both personalities exercise the packaged RUN80 command. Use `--pcmode` to
check PC-MODE banners, DOS lookup and, on NEC CPUs, a DOS COM on another
console while a CP/M-80 guest is active.

The production runs also check that a busy console rejects F1h before a child
appears. Native CHAIN keeps the caller’s UDA on early refusal and retires it
on a late allocation failure. An optional-8087 caller chains to an ordinary CMD.
The test checks its extended UDA across the handoff and a context switch.
The default PCE configuration exercises the 320-byte software-emulation UDA.
Add `--npx` with an 8087-capable PCE build to check the 352-byte hardware UDA.
On NEC, the BIOS test polls twice, reads one
key without echo and writes through CONOUT. A DOS command checks that AH=25h
can install and remove E8h/E9h hooks only outside an active guest session.

## Physical acceptance on the production image

The `--hardware-media` run saves two fresh 320 KiB images in
`tests/work/816-hardware/production/`. Boot `ccpmnative.img` as A: and insert
`816tests.img` as B:. Use Ctrl+Alt+1 and Ctrl+Alt+2 to switch consoles.

| Check | Procedure | Expected |
| --- | --- | --- |
| Preemption | Run `B:HWSPIN.COM` on console 0. While it runs, start `B:B.COM` on console 1 and type lowercase `b`. Switch back. | Console 1 prints `B RESUMED`. Console 0 is still running, then prints `SPIN PASSED`. If it had already finished, repeat with the second command typed in advance. |
| Last-guest cleanup | Start `B:A.COM` on console 0. After `A ENTERED`, issue `ABORT A 0` on console 1. Return to console 0, launch `B:C.COM`, and type lowercase `c`. | TMP regains the console after ABORT. The fresh guest prints `C RESUMED` and exits. |

Physical V20/V30 results are pending. Record the CPU, clock and observed
output. PCE's V20 and V30 models share one 8080 implementation.

## Original feasibility diagnostic

Run from the repository root after `make kernel`. Use a PCE build with NEC 8080 emulation.

```sh
python3 -B tests/816/test_816.py --pce /path/to/pce-ibmpc --cpu v20
python3 -B tests/816/test_816.py --pce /path/to/pce-ibmpc --cpu v30
```

The check rebuilds RTM and SUP in a temporary directory under `tests/work/`, links them with the existing native system modules and boots a disposable floppy. SUP installs vectors 80h–83h after XIOS initialization. RTM sets the native-mode bit in each new process's initial FLAGS.

`RUN80 name.COM` gets its own relocatable 64 KiB extra segment from the existing CCP/M loader. The first guest executes BRKEM. Further guests enter through IRET. The final guest executes RETEM. Each guest keeps its native return frames on its own launcher stack.

## Feasibility checks

Select a check with `--case`. Each uses a fresh image. The positive cases below passed on PCE's V20 and V30 models.

| Case | What it establishes |
| --- | --- |
| `normal` | Two guests block on separate consoles, return in either order, and a fresh session starts. |
| `preempt` | An 8080 loop makes no BDOS calls while another console runs DATE and another guest. Its counter advances and it checks BC, DE, HL and stacked data before exit. |
| `abort` | Negative control with the original diagnostic. After external ABORT of the only blocked guest, the supervisor still counts one. The test should fail on this build. |
| `cleanup` | External ABORT of the only guest returns the prompt. The free list covers its entire former TPA and another guest starts. |
| `survivor`, `survivor2` | External ABORT targets the first or second guest. The survivor receives input, exits normally and a fresh launch succeeds. |
| `file` | Two guests copy one sequential record using identical filenames and guest addresses in users 0 and 1 on B:. Both reads complete before either write. Host-side cpmtools checks every byte of both output files. This fixture uses ASM80 and HEXCOM from the project toolchain. |

The cleanup experiment uses two process-descriptor slots, marks the synthetic RTM abort frame as native, and calls the supervisor from RTM's common termination path. The final RETEM can then run from resident code on the termination stack. The file experiment forwards only the BDOS calls its fixture needs.

## Diagnostic hardware image

Boot `tests/work/816-hardware/ccpm816.img` as A: on a V20/V30 PC or XT compatible. This is a single 320 KiB native TMP floppy with the diagnostic kernel and commands. The tests use only the keyboard. Ctrl+Alt+1 selects console 0 and Ctrl+Alt+2 selects console 1. Type the single-letter responses in lowercase without Enter.

| Check | Keyboard procedure | Pass |
| --- | --- | --- |
| Timer preemption | On console 0 run `RUN80 HWSPIN.COM`. When `SPIN RUNNING` appears, switch to console 1, run `RUN80 B.COM`, and type `b` at `B ENTERED`. Switch back to console 0. | Console 1 prints `B RESUMED` and returns to A:. On switching back, console 0 is still running, then prints `SPIN PASSED` and returns to A:. |
| Abort the last guest | On console 0 run `RUN80 A.COM` and leave it at `A ENTERED`. On console 1 run `ABORT RUN80 0`. Switch back to console 0, wait for the prompt, run `RUN80 C.COM`, and type `c` at `C ENTERED`. | Console 0 returns to its prompt after the abort. The fresh guest prints `C RESUMED` and returns to A: without rebooting. |

If the spin finishes before you switch back, the overlap check is inconclusive. Repeat with `RUN80 B.COM` typed on console 1 in advance and press Enter there after the spin starts. Record the CPU, clock and observed result for each check.

To rebuild the floppy and rehearse both checks on PCE's V20 and V30 models, run `python3 -B tests/816/test_816_hardware.py --pce /path/to/pce-ibmpc`. The script publishes the image under `tests/work/816-hardware/` after both models pass.
