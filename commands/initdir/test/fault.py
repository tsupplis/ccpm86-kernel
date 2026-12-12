"""Link INITDIR to the fault backend and exercise failures at each boundary."""
from pathlib import Path
import subprocess
import tempfile

command = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / 'fault'
    subprocess.run(['cc', '-std=c89', '-Wall', '-Wextra', '-pedantic', '-o', exe,
                    command / 'initdir.c', command / 'test/fault.c'], check=True)
    for args in (['B:LEGACY'], ['B:file', '[LEGACY]'], ['B:[UNKNOWN]']):
        result = subprocess.run([exe, *args], capture_output=True, text=True, timeout=5)
        assert result.returncode == 1 and result.stdout.startswith('Usage:'), args
        print('PASS: rejected', ' '.join(args))
    for drive in 'ABCDE':
        run = subprocess.run([exe, drive + ':'], capture_output=True, text=True, timeout=5)
        message = ('Write and directory restoration failed.' if drive == 'E'
                   else 'Write failed. Original directory restored.')
        if (run.returncode != 1 or 'Disk verified and closed.' not in run.stdout
                or run.stdout.splitlines()[-2:] != ['ERROR: ' + message, 'INITDIR TERMINATED.']):
            raise AssertionError((drive, run.returncode, run.stdout, run.stderr))
        print('PASS:', 'rollback write failure' if drive == 'E'
              else f'partial write in sector {ord(drive) - ord("A")}')
    for drive, outcome in [('F', 'Directory written.'), ('G', 'ERROR: Write failed. Original directory restored.')]:
        run = subprocess.run([exe, drive+':'], capture_output=True, text=True, timeout=5)
        assert run.returncode == 1 and outcome in run.stdout
        assert 'Cleanup failed: cannot reset disk system.' in run.stdout
        if drive == 'G':
            assert 'Directory written.' not in run.stdout
        print('PASS: cleanup diagnostic after', 'successful rewrite' if drive == 'F' else 'rollback')
