"""Console input and VGA capture for the two native INITDIR test guests."""
import os
import subprocess
import time


class Pce:
    """Boot the selected system on its XT BIOS. The monitor advances the guest explicitly."""

    def __init__(self, config, boot, target, case, video):
        self.video = video
        folder = boot.parent
        text = config.read_text().replace('"rom"', f'"{config.parent / "rom"}"')
        text = text.replace(f'"{config.stem}.img"', f'"{boot.name}"')
        text = text.replace(f'"{config.stem[:-2]}tools.img"', f'"{target.name}"')
        text = text.replace('sdl:lowpass=5000', 'null')
        cfg = folder / 'test.cfg'
        cfg.write_text(text)
        self.process = subprocess.Popen(
            ['pce-ibmpc', '-c', cfg.name, '-t', 'null', '-g', 'vga'], cwd=folder,
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            text=True, env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy'))
        if case == 'readonly':
            self.send('m disk.ro 1')

    def send(self, command):
        self.process.stdin.write(command + '\n')
        self.process.stdin.flush()

    def screen(self):
        self.video.unlink(missing_ok=True)
        self.send(f'c 300000\nsave "{self.video.name}" bin b800:0 fa0')
        deadline = time.monotonic() + 10
        while not self.video.exists() or self.video.stat().st_size != 4000:
            if self.process.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError('PCE failed to capture the guest screen')
            time.sleep(.01)
        return self.video.read_bytes()

    def type_command(self, text):
        keys = {'\n': 'Return', ':': '+Shift Semicolon -Shift', ' ': 'Space',
                '[': 'LeftBracket', ']': 'RightBracket'}
        for char in text:
            self.send('key ' + keys.get(char, char) + '\nc 28000')

    def flush(self):
        # PCE caches floppy changes until commit or exit. Synchronize the
        # monitor before the host reads the image, keeping the guest running.
        self.send('m disk.commit 1')
        self.screen()

    def close(self):
        self.process.kill()
        self.process.wait(timeout=5)
