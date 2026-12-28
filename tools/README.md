# Product build scripts

Host scripts used by `make dist`, including imported packaging helpers. Paths are relative to the repository root.

## Kernel build

The [CON Makefile](../kernel/con/Makefile) builds both XIOS variants directly.
Run `make -C kernel/con test` for the ABI checks and size reports.

## Shared floppy packaging

Each checkout uses four local files under `tools/`. The workspace checker
`../check_shared_commands` compares their contents across CP/M-86, CCP/M-86,
Concurrent DOS 4.1 and CP/M-80. Update the four copies together. No build
reads another checkout. The tools use the Python standard library.
`media/Makefile` owns the recipes, disk format names, labels and file lists.

### Building a disk

1. `pack_media.py blank IMAGE --size KIB` creates or replaces a disposable
   image filled with E5h. KIB is 320, 720 or 1440. Make runs `mkfs.cpm`
   using the local `media/diskdefs` before installing the boot stages.
2. On 320 KiB media, `pack_floppy_320.py IMAGE --formatted --format FORMAT
   --boot BOOT --loader LOADER` requires an erased 327680-byte logical
   image. FORMAT is `cpm86-320` or `ccpm86-320`. Without `--formatted`
   it creates a fresh erased image for standalone fixture callers.
   CCP/M-86 also supplies `--label "CCPM86  31"`. A label takes 1 to 11
   ASCII bytes. Directory entry 0 holds the label with recording disabled.
   Entries 3, 7 through 63 at intervals of four hold timestamp records.
3. On 720 and 1440 KiB media, `pack_media.py install IMAGE --size KIB
   --boot BOOT --loader LOADER` checks the image length and erased prefix.
   It replaces the first 4096 bytes only. The `track` operation takes
   the same arguments and writes just those 4096 bytes to its output.
4. Each disk starts from a copy of the corresponding `blankKIB.tmp`
   template. Make runs `cpmcp` and any required attribute commands on
   that copy. CP/M-86 AT disks also use `pack_config_sector.py IMAGE atinit`
   before adding files. The template is never edited by a disk recipe.
5. For 320 KiB only, `pack_floppy_order.py twist LOGICAL PHYSICAL` writes
   tracks 0, 79, 1, 78 through 39, 40 in 4096-byte units. Use `untwist`
   to reverse the mapping before reading physical images with cpmtools.
   Both operations require exactly 327680 bytes. Larger disks need no conversion.

### Reserved bytes

All offsets below are byte offsets from the start of the logical image.
The formatter and the boot stages must agree on these values.

| Offset | Meaning |
| --- | --- |
| 0 | Boot code. At least one byte, at most 511 on 320 KiB and 510 on larger disks |
| 510–511 | 320 KiB reserves only byte 511 for 01h. Larger disks use 01h followed by 48h or 90h |
| 512–1023 | Optional configuration sector. The CP/M-86 tool recognizes little-endian DDB2h and preserves existing settings |
| 528–547 | ASCII startup command plus CR and zero padding, at most 20 bytes in total |
| 2304–4095 | Loader, 1 to 1792 bytes. Unused boot space stays E5h |
| 4096 | Start of the 64-entry directory on these 320 KiB formats |

When no configuration signature exists, the configuration tool clears that
sector, installs the BIOS defaults and writes the startup field. Use it on
a working image before physical track conversion. `make -C media clean`
removes the generated templates and disk outputs.
