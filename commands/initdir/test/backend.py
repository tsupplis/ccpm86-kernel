"""Build the Aztec backend diagnostic in isolation and boot it on disposable media."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from check import check, MEDIA

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for source in (here/'backend.c', here/'vector.asm', here.parent/'disk.h',
                   here.parent/'ccpm.c', here.parent/'xios.asm'):
        shutil.copyfile(source, work/source.name)

    def build(*args):
        subprocess.run(['aztec43_acc', '-target=cpm86', *args], cwd=work, check=True)

    build('-Ospeed', '-squeeze', '-Dsysint=testint', '-c', '-o', 'ccpm.o', 'ccpm.c')
    for source in ('backend.c','xios.asm','vector.asm'):
        build('-c', '-o', Path(source).stem+'.o', source)
    build('-o','backend.cmd','backend.o','ccpm.o','xios.o','vector.o')
    check(MEDIA/'ccpm86.img', MEDIA/'ccpmtools.img', work/'backend.cmd', 'backend', None)
