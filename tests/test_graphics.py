#!/usr/bin/env python3
"""Live enhanced-graphics regression; local inputs and disposable PCE disks."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def check(args):
    adapter = args.adapter
    fixture = args.fixture
    extension = "cmd" if fixture in ("text40native", "hercules") else "com"
    folder = Path(tempfile.mkdtemp(prefix="video-"))
    print("Diagnostics:", folder, flush=True)
    shutil.copyfile(args.image, folder / "os.img")
    shutil.copyfile(args.data, folder / "data.img")
    cfg = args.config.read_text()
    if adapter == "egamono":
        cfg, count = re.subn(r"(switches\s*=\s*)0x09", r"\g<1>0x0a", cfg)
        assert count == 1, f"{args.config}: expected one EGA switch setting"
    (folder / "test.cfg").write_text(cfg)
    commands=['c f000000']
    for char in 'b:graphics.'+extension+'\n':
        key={':':'+Shift Semicolon -Shift','.':'Period','\n':'Return'}.get(char,char)
        commands+=['key '+key,'c 200000']
    commands+=['c 4000000']*8
    segment='b000' if adapter in ('egamono','hgc','mda') else 'b800'
    commands+=[f'save "result.bin" bin {segment}:0000 fa0','save "ram.bin" bin 0000:0000 a0000','q']
    with (folder/'pce.log').open('wb') as log:
        subprocess.run([args.pce,'-c','test.cfg','-t','null','-g','ega' if adapter=='egamono' else adapter],cwd=folder,
                       input=('\n'.join(commands)+'\n').encode(),stdout=log,stderr=log,
                       timeout=60,check=True)
    video=(folder/'result.bin').read_bytes()
    screen='\n'.join(''.join(chr(c) if 32<=c<127 else ' ' for c in video[i:i+160:2]) for i in range(0,3840,160))
    if fixture=='text40':
        ram=(folder/'ram.bin').read_bytes()
        # The disk buffer can contain an unexecuted copy of the COM image.
        results = [ram[m.end():m.end()+8] for m in re.finditer(b'TEXT40 RESULT:', ram)]
        assert any(result[2:] == b'PASSED' for result in results) and 'TEXT40 FAIL' not in screen, (screen, results)
    else:
        assert fixture.upper()+' PASS' in screen and 'FAIL' not in screen,screen
    assert [l.strip() for l in screen.splitlines() if l.strip()][-1]=='A>',screen
    if adapter=='hgc' and fixture=='graphics':
        ram=(folder/'ram.bin').read_bytes()
        assert ram[0x449]==7 and int.from_bytes(ram[0x44a:0x44c],'little')==80, 'DOS exit did not restore monochrome BIOS mode/columns'
    description={"mda":"MDA text and rejection of Hercules graphics",
                 "hgc":"Hercules project DOS mode 7F: pixels/XOR, graphics text, mode query and DOS-exit restoration",
                 "egamono":"EGA monochrome 0F, pixels/XOR, bounds/pages, palette, cursor/character/scroll",
                 "vga":"CGA 4/5/6, EGA 0D/0E/0F/10 and VGA 11/12/13, pixels/XOR, bounds/pages, palettes/DAC, cursor/character/scroll",
                 "ega":"CGA 4/5/6 and EGA 0D/0E/10, pixels/XOR, bounds/pages, palette writes, cursor/character/scroll",
                 "cga":"CGA 4/5/6 mode/columns, pixels/XOR, bounds/pages, cursor/character/TTY/scroll"}[adapter]
    if fixture=='text40': description='40-column text modes 0/1, query, physical stride, cursor, characters, TTY/wrap, scroll and DOS exit'
    if fixture=='text40native': description='native-only 40-column selection, output, line insertion/deletion, bottom-row wrap and restoration'
    if fixture=='hercules': description=('native Hercules pixels/XOR, glyphs, simple/packet cursors, repeat/wrap, scrolling, bounds/pages and text restoration' if adapter=='hgc' else 'Hercules capability absent and mode rejected')
    print(adapter+': PASS: '+description+'; text restoration',flush=True)

    shutil.rmtree(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("adapter", choices=("vga", "ega", "cga", "egamono", "hgc", "mda"))
    parser.add_argument("fixture", choices=("graphics", "text40", "text40native", "hercules"))
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--pce", default="pce-ibmpc")
    check(parser.parse_args())
