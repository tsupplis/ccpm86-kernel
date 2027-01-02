# CCP/M-86 3.1 local patches

Summary of changes in the source-built PC/XT distribution, relative to
`033212a`. This is not a catalogue of historical Digital Research fixes.
User-facing commands and key bindings are documented in README.md and HELP.

## DATE/TOD: two-digit cutoff 80

DATE.CMD and TOD.CMD interpret 00–79 as 2000–2079 and 80–99 as
1980–1999, matching CDOS. The 1978 day-count epoch remains unchanged.
`tests/test_date_shortcuts.py` tests all 100 short years plus leap days against each
linked command with a private clock. HELP documents the same window.

## Console and CCP/TMP

- **Line editing:** BDOS Function 10 supports cursor movement, insertion,
  deletion, tabs and wrapped lines. Left/Right, Home/End and Delete work during
  buffered input; **Up maps exactly to Ctrl-W**. Raw application input retains
  its existing behavior.
- **Recall:** one last nonempty input line per console, including application
  Function 10 prompts. Ctrl-W recalls on an empty line and otherwise moves to
  the end. Blank or abandoned lines preserve recall; there is no history list.
  Ctrl-R/U/E behavior is documented in README.md and differs from CP/M Plus.
- **Repaint:** only the text from the first changed byte is redrawn. `ESC f`
  and `ESC e` switch the cursor of a virtual console off for a repaint and for
  a move or erase of more than one cell.
- **Prompt Ctrl-C:** PIN still attempts the abort and resets the drives, then
  queues `^C` for a process reading with console mode `pcm_prompt` (0800h,
  set by a TMP prompt). Function 10 moves to the end of the text, echoes
  `^C` there and returns an empty line.
- **CCP/TMP commands:** built-in CLS and SYSDISK, bare `?` for quick help and
  `? topic` for HELP. Command errors distinguish syntax, unavailable drives,
  memory/resources and loader failures. Unknown errors include their number.
  Idle consoles display `Terminal` in the status line. SYSDISK refuses changes
  while files are open; drive validation restores the original drive/error mode.
  Explicit drives/extensions can still select external commands. Help expansion
  rejects oversized requests without adding per-console storage.
- **SETDEF:** per-console paths of one to four drives, default `*`; search order
  CMD, CMD,SUB, CMD,DOS (default) or CMD,SUB,DOS. DOS expands to COM, EXE,
  BAT in PCTMP. Native TMP defaults to CMD and accepts CMD,COM or CMD,SUB,COM for CP/M-80 lookup. Each drive is searched in that order, followed by
  the fixed SYS-restricted system-disk fallback. Bare SETDEF displays settings,
  including Sys Disk as the last path entry. Explicit drives/extensions restrict
  lookup; explicit SUB remains available in CMD-only mode. Resident commands
  take priority for untyped names; settings are validated before atomic updates.
- **SUB execution:** uses the matching rebuilt SUBMIT with the resolved script
  drive/user, password and arguments. Nested scripts, chaining and $INCLUDE
  remain supported. Invalid CMD files stop lookup. Oversized expanded tails
  and missing SUBMIT.CMD produce errors 43/44 (126-character expanded-tail
  limit). SUBMIT is located through CMD-only lookup; the caller's working
  drive/user and ordinary explicit SUBMIT behavior are preserved.
- **Implementation:** project-local BDOS 240/F0h supports v3 path/order updates while retaining
  compatibility with drive-only v1 clients and v2 path/order updates. Settings reuse SUP's patch reserve without changing
  SYSDAT, PD or UDA layouts. Recall reserves 4 KiB in CIO; cursor state uses
  twelve bytes of the caller's stack frame. Recall truncates to the receiving
  buffer; full buffers reject overflow. Full recalled or middle-insertion lines
  wait for Return. TMP also waits for Return after a full append. Application
  reads retain automatic acceptance on a full append.
  Programmable keys outside Function 10 and PIN printer/scroll controls remain
  unchanged; normal return and process termination clear editor mode.

## Kernel and display

- Standalone BDOS excludes unavailable DOS filesystem objects. Floppy startup retains
  the system drive selected by GENCCPM. Hard-disk startup selects the BIOS boot
  disk after the installed floppies (normally C:), avoiding an erroneous B:
  selection after successful hard-disk login. Temporary-drive configuration is
  unchanged by hard-disk login. `python3 tests/test_boot_drive.py` checks the built XIOS
  startup routines with synthetic BIOS geometry and disk-login results.
- BIOS RTC startup and time-setting support preserve the software-clock fallback
  and required interrupt vectors. Date display/input handles century rollover.
- Status text is bright yellow on black. Cursor shape uses enhanced-adapter
  character height, with legacy defaults retained.
- Ctrl+Alt+1–4 selects consoles; Ctrl+Alt+Tab cycles through them. Existing
  keypad shortcuts and console ownership restrictions remain in effect.
- EGA/VGA use protected BIOS calls for CGA-compatible graphics and reliable
  text restoration. CGA intensity/palette handling and enhanced-adapter waits
  are corrected. Native EGA 640x350, 16-colour mode requires a capability probe
  and at least 128 KiB of video RAM; palette changes check graphics ownership.
  This provides no general application INT 10h gateway, custom text modes or
  graphics context switching. BIOS calls use a private 1,024-byte stack and
  preserve registers, flags and interrupt masks; graphics blocks console
  switching until text restoration.
- The graphics interface adds owner-checked XIOS function 30 palette operations
  through ESC !, plus an INT E6h capability signature for native EGA mode 10h.
  The companion library retains legacy CGA fallback and adds four-plane EGA
  drawing, XOR and 8x14 ROM-font text; older kernels reject enhanced requests
  without changing video mode.

## PC-MODE and loader hardening

- Normal kernel builds produce both PCTMP/PC-MODE and native TMP/XIOS systems.
  Separate top-level XIOS assembly wrappers share the same implementation includes.
  PCTMP uses the ordinary ASM86/H86/GENCMD build in kernel/rsp3; runtime builds
  have no dependency on private/pcmode. Media packaging includes BATCH.CMD.
- XIOS gives DOS sessions 25 text rows, hides the status line while row 25 is
  owned, and restores native 24-row operation on return. Equipment reporting
  uses cached hardware information and the console's saved entry mode. BIOS
  character-only output uses the console attribute, matching recovered XIOS.
- DOS programs read IBM PC keys. While a console runs a DOS program, XIOS
  console input returns AH=scan code and AL=ASCII, with AL=0 for function,
  keypad, Alt-letter and Alt-digit keys, and programmed function keys do not
  expand. The keyboard interrupt only records the scan code and modifiers;
  native consoles and the native XIOS are unchanged. Ctrl-keypad and
  Ctrl-Alt keys still switch consoles. Keypad 5, Alt-keypad number entry and
  Alt with other keys return nothing. An arrow key left unread when a DOS
  program ends appears as `^@` at the prompt, as on CDOS 4.1.
  `tests/test_dos_keys.py` types 35 keys in PCE and checks them against the
  IBM BIOS table (issue #38).
- PCTMP DOS console input handles two-byte extended keys (00, scan code)
  consistently. Status checks keep the 00 prefix and never read a scan byte
  as Ctrl-C, Ctrl-S or Ctrl-Q. Buffered input (0Ah) and the Ctrl-S pause drop
  extended keys. A NUL key no longer corrupts the next key. Checked by
  `tests/test_dos_keys_unit.py` on the built PCTMP.
- PCTMP validates EXE image placement against the actual allocation, excluding
  private loader storage and PSP, and reserves image plus MINALLOC. Both aligned
  and unaligned EXEs use the bounded scratch reader, avoiding final-record
  padding writes outside the allocation and rejecting premature EOF.
- Native CMD preflight rejects unsupported/duplicate group types, image lengths
  exceeding group minima, file-paragraph overflow, missing base groups and
  insufficient base-page capacity before allocation or CHAIN memory changes.
  Empty groups do not participate in relative-memory spreading.
- Native CMD relocation checks reject invalid groups, overflowing paragraph
  calculations and writes beyond the actual group extent, including reused
  shared-code extents. Premature group EOF is an error; read/abort error codes
  survive loop-counter restoration.
- Native CMD cleanup records allocations only after success. Shared-code
  attachments are tracked for rollback; failures unlink the actual newly
  created cache owner, preserving existing cached owners. Failed sharing is
  handled instead of assuming memory-descriptor allocation always succeeds.
  The rollback owner uses two spare bytes in SUP's existing patch reserve;
  SYSDAT, PD and UDA layouts are unchanged.
- Status cache invalidation also runs after window repaint, so a status refresh
  during repaint cannot leave a blank line cached as already displayed.

Validation on 22 October 2026: supervisor assembly and normal kernel/SYSGEN
build succeed. A read-only inventory of all 13 base CMD files satisfies the
new header checks. User PCE screenshots confirm row-25 ownership/status restoration
and the equipment probe. Seventeen focused native CMD cases pass under both PCTMP and native TMP, covering
header rejection, relocation bounds, truncated reads and shared failure/recovery.
A further 24 DOS/MZ/video checks pass, including stack/image bounds, valid EXE
recovery, character output, status restoration and second-console return. All six
packaged images pass payload, boot-track and size comparisons. These results do
not claim exhaustive allocation-failure or CHAIN coverage. Review notes and build logs remain in private/pcmode.

Real BATCH.CMD also passes eight grouped floppy cases: explicit and automatic BAT
selection, multiple commands, %1/%2 arguments, empty scripts, REM/blank lines,
missing-command continuation and subsequent script recovery. These use the
packaged interpreter, not the earlier routing stub; broader batch semantics
remain outside this check.

## Commands and build

| Area | Changes |
| --- | --- |
| SDIR | Link missing disk-parameter code and terminate command tails correctly. |
| DATE, SHOW, TOD, SDIR | Y2K date input/display corrections. |
| PIP | Ship PIP4 fixes; the source is shared with CDOS and prints `CONCURRENT PIP VERSION 4.1N`. BDOS requirement remains 3.1. |
| HELP | Rebuild indexed help, restore original CONFIG/maintenance/DDT86/SET/FILESPEC/window topics and examples, correct function-key defaults, and document PIP archive/confirmation options and HEX validation; support topics beyond 64 KiB. |
| DREDIX | Use BDOS keyboard input and console escapes with a local 80x24 screen buffer; preserve navigation, highlighting and console restoration. |
| SYSDISK | Reconstruct readable assembly and retain the original OS-version guard. |
| INITDIR | Rebuild with corrected PL/I object conversion: preserve frame/target relocations and reserved DATA storage. Track declaration/converter dependencies; explicit `make -C commands/initdir.pli test` exercises timestamp creation/removal on disposable disks. |
| Resident processes | Rebuild supplied sources; remove PIN's duplicate Ctrl-C declaration and obsolete standalone CLS/SYSDISK RSPs. |
| GENCCPM | Correct three-byte RTM flag serialization; size disk buffers to keep kernel/RSP data within 64 KiB. |
| Build/media | Track source dependencies, rebuild the byte-identical 4,096-byte boot track (including loader extent count), remove the alternate loader/TCOPY, and handle physical floppy track ordering, including reversed head-1 cylinders. |
| Distribution | PC-MODE and native system disks, tools, native/DOS development and maintenance disks; retain full HELP on main, provide WINDOW/WMENU plus layout samples on tools, and place DSKMAINT/HDMAINT/INITDIR plus configuration utilities and SYSTAT on maintenance. Tools and both developer disks are data-only. Select reference binaries explicitly. |

## Limits and verification

- Default process quota: **256 KiB**, summed across all owned allocations.
  GENCCPM `memmax` uses hexadecimal 16-byte paragraphs (`4000` = 256 KiB).
- Default application pool: **368 KiB**, physical 04000h–60000h, in combinable
  16 KiB partitions. Raising the quota does not enlarge this pool.
- Each 8086 segment remains limited to 64 KiB; CMD group requests and an
  application's memory model impose additional limits.

`make -C media test` verifies packaged binaries, boot-track identity, disk geometry
and image contents. It also covers booting, console switching, editing
and recall, SETDEF/search/SUB execution, command diagnostics, HELP, SDIR, SYSDISK,
DREDIX and window utilities. Separate PCE checks with IBM EGA/VGA ROMs cover
palettes, native EGA drawing and repeated graphics/text transitions.

DREDIX's README records modified-function-key overlap and missing help/tutorial
data. Detailed interfaces and implementation notes remain in the corresponding
sources; obsolete intermediate build-size figures are omitted here.

Physical hardware, other video ROMs, cross-OS Y2K compatibility and all imported
development binaries are not exhaustively tested.

BATCH.CMD is marked SYS on both system disks, allowing the SYS-restricted
system-disk fallback to find it from B:. Media verification checks this attribute.
The real-interpreter suite now passes 11 cases, adding implicit/explicit BAT
execution and arguments with B: current; all three preserve B: on return.

DOS application validation now also includes a complete MASM 1.10 → LINK 1.10 →
EXE execution → EXE2BIN → COM execution round trip, plus six supplied DOS BASIC
5.50A workflow checks covering input, arithmetic, SAVE/NEW/LOAD, rerun and SYSTEM
exit. Both generated programs and the saved BASIC program were extracted from
the test disks. The COM-convertible assembly sample has an expected no-STACK
linker warning. No kernel or application binary fixes were needed for these runs.

The same DOS toolchain also completes inside a single BAT script via the real
BATCH.CMD, with B: current and the interpreter on SYS A:. Freshly generated
OBJ/EXE/COM match the individual-command outputs byte for byte; both programs
run and the shell/status line return. This adds validation only, with no
runtime code changes.

API coverage is documented in [api.md](api.md): DOS/BIOS services, DOS 1.10
and MS-DOS 1.25 differences, native INT E0h functions and INT E6h selectors.
This is a source inventory; implemented handlers are not a full-conformance claim.

SETDEF's project-local INT E0h API moved from 165/A5h to 240/F0h because
Concurrent DOS 4.1 assigns 165 to AUX attach. SUP, SETDEF.CMD and PCTMP
are updated together; no old-number alias remains. Packet layouts v1–v3
are unchanged. Old SETDEF/PCTMP binaries require rebuilding with the kernel.
F0h is unused in the reviewed historical tables, not a universal reservation.

## DOS version query

- **NEW — INT 21h/AH=30h:** PCTMP returns AX=1901h (AL=1, AH=25 decimal), reporting 1.25. Other registers are preserved; no OEM/serial outputs are defined. This is a project extension, not a claim of complete DOS 1.25 compatibility. Native TMP is unchanged.

SETDEF source follows the command-module layout: module header, routine sections,
aligned ASM86 instructions, one instruction per line and descriptive helper labels.
This source-only cleanup preserves SETDEF.CMD byte for byte.


## PCTMP source reconstruction — 23 October 2026

RSP3 executable blocks are decoded with descriptive labels and comments; DATA
has explicit fields, buffers and tables. All eight source/include files use a
consistent layout. Annotated instruction bytes retain encodings ASM86 would
otherwise change. No runtime behaviour changes were made in this pass.

## PCTMP review repairs — 23 October 2026

- D1/D2: reuse the original decimal printer, error-table scanner and diagnostic
  renderer. Retain the improved messages, unknown error numbers and silent error 31.
- PCT-04: compare both words correctly before extending the DOS FCB file size.
- PCT-03: check the write source pointer for segment wrap and return error 2.
- PCT-01/PCT-02: reject private services above 7 and parsed drives beyond P:.
- PCT-05: return success on a matching cache entry, including high record numbers.
- PCT-06 (formerly PCT-C2): retain dirty cached data after a failed write; propagate
  failure before close/truncate/reopen/create or cache invalidation can discard it.
  Native disk-full code 2 confirms this return path is reachable.

All PCTMP fixes are mandatory. Historical build branches and binary-comparison
requirements have been removed. Native TMP and XIOS are unchanged.

During repair validation, moving CODE exposed two remaining literal table-end
addresses. EXE launch hung; the device-name scan had the same dependency. Both
now use labels (PCT-07). This was a repair-pass regression, caught and corrected
before completion, not a failure observed before the repairs.


## PCTMP bounds, cache and address repairs — 23 October 2026

- COM stack limits exclude the native process prefix; reject undersized
  allocations and load-offset overflow.
- Delete, file-size lookup and CREATE stop after a failed cache flush,
  preserving pending data and restoring the application DMA.
- Whole-record transfers stop at the segment boundary, never issue a zero-count
  native batch, and report completed records on partial writes.
- FCB device output keeps private DS while reading application data through ES.
- DEL/RENAME expansion checks its destination size and moves the actual tail.
- Zero-count ordinary FCB block writes reach truncation. Native errors propagate;
  BDOS 99 receives the last retained record index. Empty truncation uses native
  close/delete/create; close preserves the exact partial-record byte count.
- Input flushing clears private pending keys and drains extended native keys.
- Startup, service and PSP handler pointers use labels. The DOS CALL trampoline
  has enforced paragraph alignment. XIOS selectors remain named protocol values.
- Private DATA offsets derive from storage labels; hardware vector constants stay
  separate. File-slot bounds derive from the table and permit release of slot 24
  while rejecting pointers between slots.

Two source-review passes completed. Validation passed 176 focused assertions and
13 live emulator checks, including MEM 32, CALL 5, persisted truncation to 256/129/0
bytes, segment-boundary transfers, and CMD/COM/EXE execution. Native TMP and XIOS
implementations are unchanged by this repair pass.

### PCTMP: accept a full 512-byte final EXE page — 23 October 2026

The MZ guard rejected the six supplied base EXEs because their last-page
byte count is 512. Accept 0 through 512; both 0 and 512 describe a full final
page. Existing length and allocation arithmetic already handles both forms.
The earlier small executable probes did not cover the supplied base binaries.

Rebuilt RSP and kernel. The supplied DIR.EXE lists a file and returns to the
prompt in the emulator; the existing COM and EXE probes also pass. The repository's
MSMASM.EXE assembles HELLO with zero warnings and zero severe errors. The user subsequently confirmed MSMASM is working on their setup.
Boundary checks also pass: final-page count 0 loads; 513 is rejected.

Additional validation of the 512-byte-page fix: COPY copied a disposable file,
ERASE deleted it (DIR verified absence), and TIME displayed the time and returned
after Enter. LINKCMD and LINKEXE now load but produce corrupt output without returning.
Their runtime compatibility remains unresolved; loader acceptance is not reported
as application compatibility.

## Optional TYPE, SDIR and DIR paging

- TYPE.CMD and SDIR.CMD accept `[PAGE]`; resident DIR.RSP and DIR.CMD accept
  `[P]`. SDIR's `[NOPAGE]` explicitly disables pauses. Default output stays
  continuous. TYPE accepts [P01]..[P23] as alternatives to [PAGE]; old P/PNN are rejected.
- Page output counts 23 physical rows, including LF, wrapping and tabs.
  A pause is deferred until another output character exists, avoiding an
  unnecessary keypress at EOF. All prompts match native PCTMP PAUSE exactly:
  `Press any key to continue...`, with raw non-echoing BDOS 6/FD input.
- Ctrl-C stops output. DIR.RSP returns to its queue instead of terminating;
  its page state resets for every request. The two DIRM copies retain their
  existing build differences. Local pager includes keep each build standalone.
- HELP.DAT documents the options and is reindexed into HELP.HLP. The temporary
  indexer input uses tabs for multiples of eight leading spaces, preserving
  rendered columns while keeping the complete 320 KB system disk within capacity.
  Include
  dependencies rebuild DIR.RSP, DIR.CMD and TYPE.CMD when paging sources change.
  `make test` runs disposable PCE fixtures for all four variants.

## TYPE: bracketed page length

TYPE accepts [PAGE] (23 physical rows) or [PNN], with exactly two digits
01..23. Both use the same row counter, native pause prompt and Ctrl-C path.
Unbracketed P/PNN and [P] are rejected, as are zero, lengths above 23,
malformed options and extra arguments. Detailed behavior is documented in
commands/type/README.md. Regression checks cover the numeric limits,
case-insensitivity, EOF boundaries and rejection of the removed syntax.

## XIOS: WMENU compact-keyboard shortcuts

Ctrl+Alt+0 (top-row zero) and Ctrl+Alt+Esc emit the existing window-manager
wake event (7Dh), the same as Ctrl+keypad-Plus. All three bindings are decoded
in `kernel/con/xbegin.lib`; WMENU waits for the existing XIOS event and needs
no binary change. Boot a rebuilt system image to enable the new binding.
No manager is loaded automatically; WMENU must already be installed.
Console shortcuts Ctrl+Alt+1..4 and Ctrl+Alt+Tab retain their existing behavior.
`make test` exercises all three wake keys, hide, Abort, uninstalled
hotkey suppression and ordinary zero input on disposable PCE media.

WMENU/WINDOW color changes previously updated only VS_ATTRIB, so the window
kept its old colors until new text was written and the C menu command appeared
to do nothing. The tools now repaint the virtual-console attributes and redraw
the window (`RECOLOR`, ported from the Concurrent DOS 4.1 tools). This is a
tools-only fix: the kernel, PCTMP and TMP are unchanged. The live check runs
every displayed menu command and passes under both PCTMP (`ccpm86.img`) and
native TMP (both cases run through `make test`).

## Shared WINDOW/WMENU sources

The CCP/M and CDOS WINDOW/WMENU C sources are shared. BDOS 12 selects the
original public window numbering at runtime (1431h: 0..3; 1441h: 1..4),
while XIOS calls always use indices 0..3. WMENU now uses the original
highlighted selector interface from both retained OEM implementations.
Host checks cover both OS identities; PCE menu checks run under both PCTMP
and native TMP. `../check_shared_commands` confirms the shared window source
files are identical.

Under PCE, `media/ccpm86.cfg` sets `escape = "F12"`. PCE otherwise uses Esc as
its magic-key prefix: Esc is swallowed and the next key release becomes an
emulator command (for example, 0 sets CPU speed 0), so Esc/Ctrl+Alt chords
were unreliable interactively. F12 has no XT scan code and never reaches the OS.

WMENU's status-line call now passes its offset in CX and segment in DX,
matching XIOS. This corrects the blank menu exposed by the live wake test.

## Shared DATE, DIR, TYPE, SDIR, SHOW and SET sources

These sources and Makefiles are identical to CDOS 4.1 and build byte-identical
CMD files; `../check_shared_commands` covers them. Backported features:
SDIR SHORT/HELP (SHORT now uses the buffered, sorted scan), the SHOW
creation-stamp flag fix (label bit 10h, previously an uninitialised local)
and removal of SHOW's OPEN/LOCKED placeholders. SHOW and SET report
`CONCURRENT SHOW 4.1N` / `CONCURRENT SET 4.1N`.

The CDOS DOS-media code (TYPE exact EOF, SDIR `<DIR>`, SET/SHOW CP/M-media
guards) runs ungated: this kernel is built without PCMODE, never writes label
byte 15 and keeps block numbers below 8000h, so its tests cannot match. Only
SHOW's 3.3 A:..M: implicit SPACE limit is gated on BDOS version 41h; CCP/M
still lists every logged drive.

## BATCH: shell message and alias alignment

The maintained BATCH suppresses the redundant USER media note, uses the
PCTMP PAUSE wording and bypasses old DEL/RENAME aliases. Six NOPs, one JMP
and message padding preserve every original label address. The frozen
batorg build remains byte-identical; the expected-byte checker permits only
these patches and the existing zero-filled reserve. Live checks verify USER,
PAUSE, alias behavior and preservation of unrelated files.

DREDIX's original HELP.EDX/LSN.EDX are now kept beside its sources and
packaged on the extension disk with the editor.

## PCTMP: exact EXE header positioning

This is the same EXE-loader defect documented for DOS Plus 1.2 in the
[Seasip DOS Plus EXE-loader analysis](https://www.seasip.info/Cpm/dosplus_exe.html).
The historical calculation converts header paragraphs to bytes, divides by
512 and multiplies by four. It therefore discards a partial 512-byte page.
Changing the divisor alone fixes record-aligned headers but still fails on
headers such as 96 bytes. MZ header sizes are paragraphs, so the full reader
must also handle an image starting inside a 128-byte CP/M record.

The production implementation in `kernel/rsp3/pcguard.lib` already had
this complete bounded-reader correction, including image and relocation
bounds. It is retained as the reference model; no duplicate reader is added.
Its per-console CODE sidecars preserve the reconstructed DATA layout.

Both independent projects contain the same local `tests/test_exe_header.py`
and `kernel/rsp3/tests/exe_header.asm` fixtures. `make test` exercises
32/48/64/80/96/112/128/144/256/512/528/65552-byte headers, a >64-KiB image,
both full-final-page conventions, relocation, nonzero CS:IP, final image bytes,
malformed/truncated input, and COM execution after errors. NASM is used only
for disposable test programs; production assembly tools remain unchanged.

The reported DOS version is unchanged. Fixing MZ loading does not establish
full DOS 2.11 API compatibility.

Verification: all 18 EXE cases and six COM recovery runs pass on CCP/M and
CDOS independently. Packaged disk payloads, boot tracks and sizes verify.
CDOS additionally passes the 32-byte-header EXE test on FAT with output
redirection, append/echo and stderr isolation, plus the existing assembled
DOS/EXEC/critical-error regressions.

## Extended EGA/VGA modes and drawing (issue #22)

The local XIOS `egvideo.lib` adds native 60h/70h/80h/90h/A0h for BIOS
0Dh/0Eh/11h/12h/13h; existing 50h remains BIOS 10h. Native function 30,
`ESC a`, DOS mode setting and DOS mode query use the same mapping. EGA
0Dh/0Eh work with 64 KB; mode 10h retains the >=128 KB check. A separate
INT 10h/1A00h VGA display-combination probe gates 11h/12h/13h, so an EGA
with 256 KB is not mistaken for VGA. Capability selector 30 returns bit 0
for mode 10h, bit 1 for 0Dh/0Eh and bit 2 for the VGA modes and DAC.

Graphics drawing uses captured video firmware through the existing XIOS
private stack and PIC guard. Planar drawing calls the captured ROM vector,
never the DOS-intercepted INT 10h. Its register results are captured before
restoring XIOS registers. There is no new component dependency or call back
from XIOS into PCTMP; each project contains its own helper and build inputs.

The graphics owner can use cursor, character read/write, TTY, scroll,
pixel read/write, EGA palette entry writes, VGA palette entry reads and VGA DAC entry services. Pixel
coordinates, page zero, scroll rectangle order/bounds and palette fields
are checked before firmware entry. Mode 13h is the firmware-configured
chain-4 byte-per-pixel mode, with a separate A000h byte backend. It restores
sequencer map masks, graphics-controller state and their index selectors
after each access. Its full 8-bit colour is retained, unlike the
planar bit-7 XOR convention. VGA DAC entries 0–255 use 6-bit RGB components.
The extended packet ABI is documented in `api.md`; legacy native simple
selectors and text/CGA paths remain separate. Text restoration reloads the
ROM text mode/font before redrawing the console. No saved graphics contexts,
EGA monochrome 0Fh, VESA, arbitrary pages or font-loading API is introduced.

`make test` runs assembled-XIOS validation with synthetic ROM
results, then disposable PCE VGA, EGA and CGA graphics runs. NASM builds only these
host-side test fixtures; production assembly still uses ASM86.

The CGA regression also exposed stale BIOS mode metadata when the native
XIOS programs a physical CGA directly. The ROM pixel writer then treats
640x200 mode 6 as the wrong pixel packing. Legacy text/graphics mode changes
now synchronize BDA mode, column count, page size and page-zero offset;
text restoration updates the same fields. CGA drawing stays on its existing
backend; this does not route CGA through the enhanced planar driver.

Original EGA ROM graphics teletype can issue nested INT 10h calls. The
existing masked firmware guard now saves the live INT 10h vector on its
private stack, temporarily points it at captured firmware, and restores
the intercepted vector before restoring the PIC mask. Nested ROM services
therefore stay in the ROM instead of reentering PCTMP and overwriting its
per-console interrupt frame. The native-only build has no PCTMP vector to
replace. The graphics live fixture checks teletype drawing and cursor advance.

Validation: 177 assembled-XIOS cases; live PCE VGA/EGA/CGA graphics,
including teletype; kernel regressions and every packaged image payload.

## Shared SET source: guarded CDOS FAT HIDDEN option

SET retains the shared CDOS source and adds `[HIDDEN=ON|OFF]` only for
actual FAT media with the project-local BDOS 230 capability handshake.
The CCP/M kernel does not implement 230 and its current PC-MODE build has
no FAT support: the media guard rejects HIDDEN before calling that function.
Existing CP/M attributes, passwords, labels and stamps are unchanged.
The common `scd.a86` supplies a small PL/M data-segment helper for the far
FCB packet when running on a supporting CDOS kernel. Both command builds
and maintained help are refreshed; no CCP/M kernel API or FCB bit assignment
is changed. See the SET README for the conditional option.

## Shared DIR/SDIR and explicit SYSTEM/HIDDEN browsing

DIR.CMD now uses the shared CDOS parser/filter source, including [Gn]
validation and exclusive [S] selection. Actual FAT metadata guards HIDDEN
recognition; native CP/M files retain their normal interpretation.
SDIR retains HIDDEN separately and displays Sys/Hid/S+H in FULL. Its default
is deliberately normal-only on both projects; [DIR SYS] restores the old
all-files view. [SYS] groups SYSTEM and FAT HIDDEN. No BDOS 230 dependency.

### DCOPY/DCOMP: 8/9-sector raw floppy support

The shared command sources now select BIOS (CP/M-86 1.1), legacy XIOS
(CCP/M-86 3.1), capability-checked updated CCP/M XIOS, or CDOS 4.1 physical
XIOS I/O. FAT12 BPB validation and retried sector-nine probes select eight/nine
sectors conservatively; [8]/[9] provide explicit selection. Unknown media is
never treated as eight sectors merely because a ninth-sector read failed.
DCOMP checks both geometries. DCOPY formats the target to the source geometry
before writes, removing leftover sector-nine tracks when copying eight-sector
media. Both remain filesystem-independent and copy existing boot code unchanged.

All head buffers and verification/format DMA use physical 8 KiB alignment,
avoiding 64 KiB DMA boundary crossings for 4608-byte tracks. Padding is zeroed
before comparison. Uninitialized DMA buffers are at the end of the CMD group:
MIN reserves them, while LEN omits checked zero bytes from disk. Native prompt
reads use raw function 6/FDh to sleep for PIN instead of starving its lower
priority in a busy loop. Cleanup restores the original INT 1Eh vector, locks,
priority, console state and media login records. Each project owns its sources,
Makefile and simulations, without sibling build dependencies.

### Native raw-floppy XIOS services for nine-sector maintenance

The original driver fixes both EOT and legacy format commands at eight
sectors. Added variable format 29 and physical read/write 35/36, with safe
capability discovery through existing function 14 (CX=0, DX=444Bh, SI=534Bh;
AX=4B44h/DX=0101h). Original kernels ignore the extra query registers and are
never called through an unknown new entry. Both PC-MODE and native-only XIOS
builds retain identical service numbers; legacy 10/11/15 remain unchanged.

`xdiskraw.lib` preserves the 8080-model flat ORG layout explicitly. Raw I/O
validates physical head/cylinder, drive and a single-head 1–9 sector request,
uses nine-sector EOT only for that request and restores eight afterward.
Variable formatting accepts caller CHRN DMA and gap/fill, with a DMA count of
four bytes per sector rather than the read/write sector byte count. Its
active state is cleared on return. These privileged maintenance entries rely
on the caller's existing MXdisk/console/process exclusion protocol. No FAT
mounting, DOS interrupt routing or ordinary filesystem geometry is changed.

Original CCP/M kernels retain the legacy eight-sector path. The rebuilt tools
refuse nine-sector access unless the capability query succeeds; the extended
XIOS and new commands must therefore be installed together for 360K support.
CP/M-86 needs no kernel change: its backend uses BIOS INT 13h and temporarily
installs its own INT 1Eh table. CDOS uses its existing equivalent services.

Validation covers both XIOS profiles (62 assembled boundary/state/DMA cases),
266 command simulations per project, and actual PCE copy/compare tests on all
three kernels. Mixed eight/nine-sector comparisons are rejected; BPB arithmetic
preserves the selected drive before probing its ninth sector. These tests use
only disposable images, and compare the complete physical image after copying.

BIOS-format correction: CP/M INT 13h/AH=05h reads the sector-ID count from
the INT 1Eh table. DCOPY now selects eight/nine there for each format call,
then restores nine for geometry probes without changing returned AX/CF.
The regression harness checks this count; native XIOS formatting is unchanged.

## DIR combined options and resident filter consistency

DIR.CMD and DIR.RSP now consume each P/S/Gn option in a token. Previously
[SP] enabled S but silently ignored P, while [PG0] was rejected. Compact
options in either order, whitespace/comma tokens and separate bracket groups
are accepted; Gn requires digits in the range 0..15. Unknown letters and
filename-style option extensions are rejected instead of partially applied.

The resident RSP's S filter is also aligned with the documented standalone
policy: system files only, rather than normal plus system files. Its page,
abort, user and filter state resets at every queue request. No kernel API changes.

The native option matrix exercises DIR.RSP/DIR.CMD and unchanged SDIR/TYPE on
disposable disks. TYPE has one paging setting and accepts it with an inline
password; SDIR retains its space/comma-separated keyword lists and modifiers.

## CGA graphics services and truthful mode queries

- DOS INT 10h now uses the existing guarded graphics packet/ROM path in
  modes 04h/05h/06h for cursor, character read/write, teletype, scrolling and
  pixel operations. Page-zero, foreground-owner and coordinate checks apply.
  AH=0Bh keeps its existing palette ABI; EGA palette/DAC packets are rejected.
- XIOS function 30 CH=4 returns the actual native mode and 40/80 columns.
  DOS dispatch and AH=0Fh use it. CH=1 retains its historical behavior,
  including CDOS's graphics-as-text result, for existing native callers.
- Graphics regressions cover CGA modes on CGA, EGA and VGA, exact mode/column
  queries, pixels/XOR, bounds/pages, character readback, TTY cursor advance,
  scrolling and return to text. Assembled-XIOS tests cover cursor/rectangle
  bounds, ownership, raw queries and unchanged legacy queries.
- That CGA patch did not add EGA monochrome; the subsequent VGA-only
  extension is documented below.

## 40-column text

BIOS text modes 00h/01h are now implemented as exclusive foreground screens,
following CDOS's ownership pattern. Native XIOS selectors 02h/03h and ESC a
parameters 00h/01h select them too. The captured BIOS configures each adapter;
native output, cursor addressing, repeat counts, wrapping and line operations
use 40 columns. Returning to normal text or leaving DOS restores the saved
80-column image and cursor. CGA retrace-synchronized backward copies now
keep the source pointer consistent when a burst starts, fixing native line
insertion. No EGA monochrome graphics mode is added.

`make test` runs booted CGA/EGA/VGA fixtures, including native-only
CCP/M selection, output and restoration. The existing graphics regression
suite remains separate.

## EGA monochrome graphics

Mode 0Fh (640×350 monochrome) follows the existing guarded BIOS graphics
path on EGA with a monochrome monitor and on VGA. Native mode B0h, ESC a
parameter 0Fh and DOS INT 10h expose the same mode; capability bit 3
advertises it. Existing mode numbers and capability bits keep their meaning.
EGA monochrome retains its mode-7 text console and rejects colour modes.
The IBM VGA BIOS requires matching equipment video bits for mode 0Fh;
these return to their startup selection for colour graphics and text.

`make test` includes PCE EGA monochrome (switches 0x0a), colour
EGA, VGA, CGA and Hercules. Tests cover pixel read/write and XOR, bounds,
page rejection, graphics characters/TTY, scrolling, mode queries, actual
BIOS modes and text restoration. Hercules mode 7Fh and native graphics
are covered by the Hercules tests described below.

## Native Hercules foundation

CCP/M detects legacy Hercules vertical sync and exposes native mode C0h
and capability bit 4. The page-zero backend programs 720×348 graphics,
implements bounded pixel reads/writes and XOR, and restores the saved
monochrome text console. It shares the existing graphics-owner checks and
mode descriptor table; the DOS interface is described below.

`make test` checks bank addressing, last-pixel placement,
bounds/page rejection, XOR, saved text restoration and plain-MDA rejection.

## Native Hercules graphics text

Added 90×43 software text cells, logical cursor state, glyph read/write,
character XOR, repeat clipping, teletype controls/wrapping and rectangular
scrolling in both directions. Rendering uses the PC ROM 8×8 font and an
optional INT 1Fh extension; readback matches actual framebuffer bytes.
No shadow character buffer is allocated. Text leaves the bottom four
raster lines intact. Palette operations and nonzero pages remain rejected.

Native PCE checks cover glyph bytes, present/missing extension fonts,
character XOR, simple and packet cursor interfaces, repeated writes across
rows, bottom-row teletype scrolling, rectangle movement/clearing and saved
text restoration. VGA and EGA monochrome regressions also pass.

## Hercules DOS interface

Project INT 10h mode 7Fh and ESC a parameter 7Fh select native C0h on
Hercules. PCTMP mode dispatch/query and packet forwarding include the new
entry. Firmware data records the matching mode, columns and page size;
mode 07h and DOS termination restore mode 7, 80 columns and saved text.
The Hercules text-reset helper now preserves the registers expected by
its caller, including the requested native mode in CH.

PCE tests cover DOS pixel/text services, explicit and exit restoration,
the escape alias, native post-restoration mode queries, and rejection on
plain MDA, VGA and EGA monochrome. No CDOS changes are part of this step.

## XIOS independent assembly

Replaced the monolithic ASM86 build with three RASM86 objects: core, console
and devices, linked into one XIOS component. Both PC-MODE and native flavours
use the same maintained sources. Shared declarations retain the fixed header
and system-field ABI. Runtime calls remain near calls within one loaded segment.
No new kernel module, resident process or segment is introduced.

PC-MODE use factors are 39%/59%/35%; native-only 38%/52%/35%. Both CON file
sizes and rounded loaded sizes match the prior build. Linked bytes differ
because code/data placement and equivalent assembler encodings change.
Build checks validate the fixed ABI and entry jumps. Graphics and disk unit
checks pass; the identical prototype passed PCE native/DOS Hercules, VGA,
EGA monochrome and native CGA 40-column tests, plus RTC checks.
