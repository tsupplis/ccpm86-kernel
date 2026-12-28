"""Run one RUN80 case with the kernel's machine configuration and private disks."""
from contextlib import contextmanager
import os
import re
import subprocess


@contextmanager
def session(work, kernel, cpu, pce, *, npx=False):
    """Boot work/os.img and work/data.img. The caller owns both disposable files."""
    # The kernel has already set the ROM path, null devices and drive names.
    # Select only the requested processor, leaving the machine model intact.
    config = (kernel / "pce.cfg").read_text()
    config, count = re.subn(r'(\bcpu\s*\{\s*model\s*=\s*)"[^"]+"', rf'\g<1>"{cpu}"', config)
    if count != 1:
        raise ValueError(f"{kernel}/pce.cfg: expected exactly one CPU model")
    if npx:
        config += '\nnpx { model = "8087" }\n'
    (work / "test.cfg").write_text(config)

    with (work / "monitor.log").open("w") as log, subprocess.Popen(
        [pce, "-c", "test.cfg", "-t", "null", "-g", "vga"], cwd=work,
        stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, text=True,
        env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    ) as process:
        try:
            yield process
            # Close the disk images before Make or the guest checks read them.
            process.stdin.write("q\n")
            process.stdin.flush()
            if process.wait(timeout=10) != 0:
                raise RuntimeError(f"PCE exited with status {process.returncode}")
        finally:
            if process.poll() is None:
                process.kill()
