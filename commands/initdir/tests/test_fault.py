"""Link INITDIR to the fault backend and exercise failures at each boundary."""
from pathlib import Path
import subprocess
import tempfile

command = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / 'fault'
    subprocess.run(['cc', '-std=c89', '-Wall', '-Wextra', '-pedantic', '-o', exe,
                    command / 'initdir.c', command / 'tests/fault.c'], check=True)
    for args in (['B:LEGACY'], ['B:file', '[LEGACY]'], ['B:[UNKNOWN]']):
        result = subprocess.run([exe, *args], capture_output=True, text=True, timeout=5)
        assert result.returncode == 1 and result.stdout.startswith('Usage:'), args
        print('PASS: rejected', ' '.join(args))
    # A..D stop during a partial write in each output sector. E and H
    # distinguish a preflight read error from one after a successful write.
    for drive, message in zip('ABCDEFGHIJ', [
        'Directory write failed.']*4 + ['Directory read failed.', 'Directory written.',
        'Directory write failed.', 'Directory read failed.', 'Wrong password.',
        'Directory changed during conversion.']):
        run = subprocess.run([exe, drive+':'], capture_output=True, text=True, timeout=5)
        assert run.returncode == 1 and 'Disk verified and closed.' in run.stdout, run
        assert message in run.stdout and run.stdout.rstrip().endswith('INITDIR TERMINATED.'), run
        partial = 'Directory may be partially converted.' in run.stdout
        assert partial == (drive in 'ABCDGH'), run
        assert ('Cleanup failed: cannot reset disk system.' in run.stdout) == (drive in 'FG'), run
        print('PASS:', drive, message)
