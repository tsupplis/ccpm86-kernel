"""Compare complete physical sectors against independently placed directory entries."""
import os
from pathlib import Path
import subprocess
import tempfile

from test_records import protected_files, record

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
    (work/'after').write_bytes(before)
    expected = [empty, empty, empty, stamp] * (slots//4)
    for slot, entry in zip((0,1,2,4,5,6,8), entries+[tail]):
        expected[slot] = entry
    expected[3] = (bytes([33]) + bytes(range(1,9)) + bytes([0x80,0])
                   + bytes(range(21,29)) + bytes([0x40,0]) + bytes(11))
    subprocess.run([work/'layout', 'B:'], cwd=work, check=True, capture_output=True,
                   timeout=10, env=dict(os.environ, SECTOR_BYTES=str(sector), SLOTS=str(slots)))
    assert (work/'after').read_bytes() == b''.join(expected) + padding
    print(f'PASS: {sector}-byte sectors, {slots} slots, reversed XFCBs={reverse}')


def exercise_overflow(work, legacy, compact):
    # The first 32 records fill the cache. Record 32 and the first two
    # on disk all match the same name, with distinct timestamp bytes.
    # LEGACY visits the four file extents backwards and consumes matches
    # in order inside a shrinking prefix. Extra unmatched XFCBs keep all
    # three candidate positions searchable; the fourth match must miss.
    slots, sector = 100, 512
    name = b'SHARED  DAT'
    file = record(0, name)
    other = record(16, b'OTHER   DAT')
    xs = [record(16, name, extent=0x40)[:24]+bytes([i])*8 for i in (1,2,3)]
    live = [file]*4 + [other]*31 + xs + [other]*6
    rows = [empty]*slots
    rows[:len(live)] = live
    if compact:
        rows[-1], rows[len(live)-1] = rows[len(live)-1], empty
    else:
        # Keep a hole ahead of the first on-disk XFCB.
        rows.insert(1, empty)
        rows.pop()
    target = work/'after'
    padding = bytes([0xab]) * (-(slots*32) % sector)
    target.write_bytes(b''.join(rows)+padding)
    packed = live if compact else rows[:len(live)+1]
    expected = [empty, empty, empty, stamp]*(slots//4)
    for i, e in enumerate(packed):
        expected[i+i//3] = e
    fields = [0,3,2,1] if legacy else [1]*4
    for i, n in zip((i for i,e in enumerate(expected) if e == file), fields):
        if n:
            tail = bytearray(expected[i|3])
            offset = 1+10*(i%4)
            tail[offset:offset+9] = bytes([n])*8 + bytes([0x40])
            expected[i|3] = bytes(tail)
    args = [work/'layout', 'B:'] + (['[LEGACY]'] if legacy else [])
    env = dict(os.environ, SECTOR_BYTES=str(sector), SLOTS=str(slots))
    subprocess.run(args,cwd=work,env=env,check=True,capture_output=True,timeout=10)
    wanted = b''.join(expected)+padding
    assert target.read_bytes() == wanted
    # Pollute all stamp fields. CLEAR must reconstruct the same complete
    # directory using the already-stamped (unshifted) overflow position.
    dirty = bytearray(wanted)
    for i in range(3,slots,4):
        dirty[i*32+1:i*32+32] = bytes([0xdb])*31
    target.write_bytes(dirty)
    subprocess.run(args,cwd=work,env=dict(env, ANSWERS='YNY'),check=True,
                   capture_output=True,timeout=10)
    assert target.read_bytes() == wanted
    subprocess.run(args,cwd=work,env=dict(env, ANSWERS='YNY', EXPECT_NO_WRITE='1'),
                   check=True,capture_output=True,timeout=10)
    print(f'PASS: overflow enable and clear, compact={compact}, legacy={legacy}')


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    subprocess.run(['cc','-std=c89','-Wall','-Wextra','-pedantic','-o',work/'layout',
                    here.parent/'initdir.c',here/'diskfile.c'],check=True)
    for sector, slots in ((128,64), (512,2052), (4096,260)):
        for reverse in (False, True):
            exercise(work, sector, slots, reverse)
    for legacy in (False, True):
        for compact in (False, True):
            exercise_overflow(work, legacy, compact)
