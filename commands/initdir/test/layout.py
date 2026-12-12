"""Compare complete physical sectors against independently placed directory entries."""
import os
from pathlib import Path
import subprocess
import tempfile

from records import protected_files, record

here = Path(__file__).resolve().parent
empty = bytes([0xe5]) + bytes(31)
stamp = bytes([33]) + bytes(31)


def exercise(work, sector, slots, reverse):
    # Include two users with the same filename, both XFCB orders, an EX
    # outside EXM and a later extent module with EX=0. Only the two first
    # physical extents own a timestamp field. EX=1 is valid when EXM=1.
    entries = protected_files(reverse)
    entries[0] = record(0, b'SHARED  DAT', extent=1)
    entries.append(record(0, b'SHARED  DAT', module=1))
    # Put a live extent at the end so compacting must cross every intervening
    # physical sector. Non-directory bytes in the last sector must survive.
    tail = record(3, b'LAST    BIN')
    padding = bytes([0xa7]) * (-(slots * 32) % sector)
    before = b''.join(entries + [empty]*(slots-len(entries)-1) + [tail]) + padding
    for name in ('before', 'after'):
        (work/name).write_bytes(before)
    expected = [empty, empty, empty, stamp] * (slots//4)
    for slot, entry in zip((0,1,2,4,5,6,8), entries+[tail]):
        expected[slot] = entry
    expected[3] = (bytes([33]) + bytes(range(1,9)) + bytes([0x80,0])
                   + bytes(range(21,29)) + bytes([0x40,0]) + bytes(11))
    subprocess.run([work/'layout', 'B:'], cwd=work, check=True, capture_output=True,
                   timeout=10, env=dict(os.environ, SECTOR_BYTES=str(sector), SLOTS=str(slots)))
    assert (work/'after').read_bytes() == b''.join(expected) + padding
    print(f'PASS: {sector}-byte sectors, {slots} slots, reversed XFCBs={reverse}')


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    subprocess.run(['cc','-std=c89','-Wall','-Wextra','-pedantic','-o',work/'layout',
                    here.parent/'initdir.c',here/'diskfile.c'],check=True)
    for sector, slots in ((128,64), (512,2052), (4096,260)):
        for reverse in (False, True):
            exercise(work, sector, slots, reverse)
