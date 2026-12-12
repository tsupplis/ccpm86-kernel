"""Console input and VGA capture for the two native INITDIR test guests."""
import json
import os
import select
import subprocess
import time


class Qemu:
    """Boot the CCP/M-86 system and run continuously between QMP requests."""

    def __init__(self, boot, target, case, video):
        args = ['qemu-system-i386', '-machine', 'pc', '-accel', 'tcg', '-m', '16',
                '-display', 'none', '-serial', 'none', '-monitor', 'none', '-qmp', 'stdio',
                '-net', 'none', '-boot', 'a', '-no-fd-bootchk', '-no-reboot']
        # Both images are temporary copies: writes must persist for validation.
        for index, path in enumerate((boot, target)):
            protection = ',readonly=on' if case == 'readonly' and index == 1 else ''
            args += ['-drive', f'file={path},format=raw,if=floppy,index={index}{protection}']
        self.video = video
        self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0)
        try:
            self.receive()
            self.command('qmp_capabilities')
        except BaseException:
            self.close()
            raise

    def receive(self):
        stdout = self.process.stdout
        assert select.select([stdout], [], [], 10)[0], 'QMP timeout'
        return json.loads(stdout.readline())

    def command(self, name, arguments=None):
        request = {'execute': name, 'arguments': arguments or {}}
        self.process.stdin.write((json.dumps(request) + '\n').encode())
        while True:
            reply = self.receive()
            if 'error' in reply:
                raise RuntimeError(reply['error'])
            if 'return' in reply:
                return reply['return']

    def monitor(self, text):
        return self.command('human-monitor-command', {'command-line': text})

    def screen(self):
        result = self.monitor(f'pmemsave 0xb8000 4000 "{self.video}"')
        assert not result, result
        return self.video.read_bytes()

    def type_command(self, text):
        keys = {'\n': 'ret', ':': 'shift-semicolon', ' ': 'spc',
                '[': 'bracket_left', ']': 'bracket_right'}
        for char in text:
            self.monitor('sendkey ' + keys.get(char, char) + ' 50')
            time.sleep(.12)

    def flush(self):
        # QEMU writes the raw image directly.
        pass

    def close(self):
        self.process.terminate()
        self.process.wait(timeout=5)


class Pce:
    """Boot CDOS on its XT BIOS. The monitor advances the guest explicitly."""

    def __init__(self, config, boot, target, case, video):
        self.video = video
        folder = boot.parent
        text = config.read_text().replace('"rom"', f'"{config.parent / "rom"}"')
        text = text.replace('"cdos86.img"', f'"{boot.name}"')
        text = text.replace('"cdostools.img"', f'"{target.name}"')
        text = text.replace('sdl:lowpass=5000', 'null')
        cfg = folder / 'test.cfg'
        cfg.write_text(text)
        self.process = subprocess.Popen(
            ['pce-ibmpc', '-c', cfg.name, '-t', 'null', '-g', 'vga'], cwd=folder,
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            text=True, env=dict(os.environ, SDL_AUDIODRIVER='dummy'))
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
