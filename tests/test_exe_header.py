#!/usr/bin/env python3
"""Same EXE-loader regression in each independent kernel project.

NASM assembles disposable test programs only. Every emulator/disk is temporary;
no sibling source, build output or runtime participates in this test.
"""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent.parent
MEDIA=ROOT/'media'
KERNEL = ROOT / 'kernel/tests/work'
FIXTURE=ROOT/'kernel/rsp3/tests/exe_header.asm'
# All possible paragraph offsets within a 128-byte record, larger headers,
# a >64-KiB image and both 0/512 full-final-page conventions.
CASES=[(h,337,'valid') for h in [32,48,64,80,96,112,128,144,256,512,528,65552]]
CASES += [(32,65553,'valid'),(48,464,'full512'),(512,512,'full512'),
          (32,337,'truncated'),(32,337,'bad-header'),(32,337,'bad-signature')]
# MZ value 4 occurs in genuine short pages and in older full pages.
CASES += [(32,484,'shared4'),(512,516,'valid'),(512,1024,'full4')]


def check(start, load_error, pce, kernel):
    cases=CASES[start:start+3]
    with tempfile.TemporaryDirectory(prefix='exe-') as temporary:
        folder=Path(temporary)
        def run(*args):
            result=subprocess.run(args,cwd=MEDIA,capture_output=True)
            assert result.returncode==0,(args,result.stderr.decode(errors='replace'))
            return result
        twist=str(ROOT/'tools/pack_floppy_order.py')
        shutil.copyfile(kernel / 'os.img',folder/'os.img')
        logical=folder/'logical.img'
        shutil.copyfile(kernel / 'blank.raw', logical)
        for local,(header_bytes,image_bytes,kind) in enumerate(cases):
            number=start+local
            payload=folder/'payload.bin'
            run('nasm','-f','bin',str(FIXTURE),'-DCASEID='+str(number),
                '-DTARGET_BYTES='+str(image_bytes),'-o',str(payload))
            image=payload.read_bytes()
            size=header_bytes+len(image)
            last=size%512
            if kind=='full512':last=512
            if kind=='full4':last=4
            # Relocation at header byte 28 targets image offset 0, segment 0.
            header=struct.pack('<14H',0x5a4d,last,(size+511)//512,1,
                               header_bytes//16,0x200,0xffff,0,0x1800,0,0,1,28,0)
            header+=struct.pack('<HH',0,0)+b'\0'*(header_bytes-32)
            executable=bytearray(header+image)
            if kind=='truncated':executable=executable[:header_bytes+16]
            if kind=='bad-header':struct.pack_into('<H',executable,8,1)
            if kind=='bad-signature':executable[:2]=b'ZZ'
            target=folder/f'h{number:02}.exe'
            target.write_bytes(executable)
            run('cpmcp','-f','ccpm86-320',str(logical),str(target),'0:'+target.name)
            if kind=='shared4':
                run('cpmchattr','-f','ccpm86-320',str(logical),'s','0:'+target.name)
        # COM loading and post-failure recovery in every emulator batch.
        com=folder/'control.com'
        run('nasm','-f','bin',str(FIXTURE),'-DCOM','-DCASEID='+str(start),'-o',str(com))
        run('cpmcp','-f','ccpm86-320',str(logical),str(com),'0:control.com')
        run('python3',twist,'twist',str(logical),str(folder/'data.img'))
        shutil.copyfile(kernel / 'pce.cfg', folder / 'pce.cfg')
        commands=['c f000000']
        def command(text,label):
            for char in text+'\n':
                key={':':'+Shift Semicolon -Shift','.':'Period',' ':'Space','\n':'Return'}.get(char,char)
                commands.extend(['key '+key,'c 200000'])
            commands.extend(['c 8000000',f'save "{label}.bin" bin b800:0000 fa0'])
        for local,(_,_,kind) in enumerate(cases):
            number=start+local
            if kind=='shared4':command('user 1','user1')
            command(f'b:h{number:02}.exe',f'h{number:02}')
            if kind=='shared4':command('user 0','user0')
        command('b:control.com','control')
        commands.append('q')
        with (folder/'pce.log').open('wb') as log:
            subprocess.run([pce,'-c','pce.cfg','-t','null','-g','vga'],
                           cwd=folder,input=('\n'.join(commands)+'\n').encode(),
                           stdout=log,stderr=log,timeout=60,check=True)
        def screen(label):
            video=(folder/(label+'.bin')).read_bytes()
            return '\n'.join(''.join(chr(v) if 32<=v<127 else ' ' for v in video[i:i+160:2])
                             for i in range(0,3840,160))
        for local,(header_bytes,image_bytes,kind) in enumerate(cases):
            number=start+local
            text=screen(f'h{number:02}')
            lines=[line.strip() for line in text.splitlines() if line.strip()]
            expected=f'EXE H{number:02} PASS'
            if kind in ['valid','full512','full4','shared4']:
                assert expected in text and f'EXE H{number:02} FAIL' not in text,(header_bytes,image_bytes,text)
            else:
                # The shell must reject this file before the EXE can report any result.
                name=f'b:h{number:02}.exe'
                assert lines[-4:]==['A>'+name,load_error,
                                    'Command = '+name,'A>'],(kind,text)
                assert f'EXE H{number:02} ' not in text,(kind,text)
            assert lines[-1]==('1A>' if kind=='shared4' else 'A>'),(kind,text)
        text=screen('control')
        assert f'COM H{start:02} PASS' in text,text
        assert [line.strip() for line in text.splitlines() if line.strip()][-1]=='A>',text
    print(f'PASS: EXE cases {start:02}–{start+len(cases)-1:02}; relocation, entry, tail bytes and COM recovery',flush=True)


if __name__ == "__main__":
    # Each batch fits on one data disk and ends with a COM recovery check.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, type=int, choices=range(0, len(CASES), 3))
    parser.add_argument("--load-error", required=True, help="exact shell rejection message")
    parser.add_argument("--pce", default="pce-ibmpc")
    parser.add_argument("--kernel", type=Path, default=KERNEL)
    args = parser.parse_args()
    check(args.start, args.load_error, args.pce, args.kernel.resolve())
