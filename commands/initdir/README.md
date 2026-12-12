# INITDIR

Run `INITDIR B:` to prepare an already formatted CP/M directory for timestamping.
When stamps already exist, INITDIR offers to recover their directory space or
clear them. Plain INITDIR copies both dates and the password-protection mode
from each matching extended file control block (XFCB).

INITDIR requires Concurrent BDOS 3.1 or later and accepts CP/M-format media.

## Historical handling of protected files

Use `INITDIR B: [LEGACY]` or `INITDIR B: [LEGACY` to reproduce the original
PL/I command's order-dependent lookup when adding or clearing stamps.
For normal use, omit the option. Removing stamp entries works the same either way.

For example, two users can have protected files with the same name and different
dates and protection modes. If their password records occur in reverse order,
the original INITDIR can find one record and overlook the other. The affected
file's new timestamp entry then contains zero for both dates and for the
protection mode, even though its password record is still present. CCP/M
software reading the timestamp entry can show blank dates and report the file
as unprotected. During later password-error handling, CCP/M can discard a
password record whose timestamp entry reports zero protection.

Use `[LEGACY]` when you need the historical lookup result. `INITDIR [HELP]`
displays the syntax and consequences before selecting a disk. Compatibility
covers the PL/I in-memory matching rule. The original PL/I runtime could
split the records into batches of a different size when memory was scarce.

## Memory and disk errors

Both modes use two fixed 4 KiB sector buffers and keep up to 32 password
records in memory. Additional records are looked up on disk. A 2,048-entry
hard disk directory uses the same workspace as a 64-entry floppy directory.

Before writing, INITDIR reads the directory and checks its entries, protected
labels and available space. When it needs to compact the directory, it moves
live entries towards the start, then inserts timestamp slots working backwards
from the end. A disk error after writing starts can leave a partly converted
directory. Restore the disk from a backup if this happens.
