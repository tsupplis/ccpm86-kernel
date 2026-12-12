# INITDIR

Run `INITDIR B:` to prepare an already formatted CP/M directory for timestamping.
When stamps already exist, INITDIR offers to recover their directory space or
clear them. Plain INITDIR copies both dates and the password-protection mode
from each matching extended file control block (XFCB).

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

Select this option when the historical directory result matters. Its scope is
the original in-memory XFCB lookup. The PL/I command could make extra passes
when its password-record table filled. The C command needs room for its
directory snapshot and lookup tables; insufficient workspace stops the
operation before any directory write. Memory allocation, console input and write
recovery use the C implementation in both modes. `INITDIR [HELP]` displays
the syntax and consequences before selecting a disk.
