# CON — kernel module build.
# all builds local outputs; clean removes generated files.

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
RASM86=pcdev_rasm86
LINK86=pcdev_linkcmd

SNIPPETS=bdos.con sup.con rtm.con cio.con sysdat.con xios.con xiosnat.con mem.con supnat.con

all: $(SNIPPETS)

# Three independent XIOS modules; fixed ABI checked before publication.
XIOS_SOURCES=$(wildcard xios/*.a86 xios/*.inc xios/*.lib xios/*.json)
xios.con xiosnat.con: xios/pcdisks.lib $(XIOS_SOURCES) pcmode.lib ../../tools/build_ccpm86_xios.py
	python3 ../../tools/build_ccpm86_xios.py $(basename $@)
	@cmdinfo $@

# Track shared layouts where they are assembled, before GENCMD or LINK86.
CODE_H86 = sup.h86 supnat.h86 rtm.h86 cio.h86 mem.h86
$(CODE_H86) sysdat.h86 bdos.obj: cpyright.def modfunc.def pd.def qd.def data.bdo
$(CODE_H86) sysdat.h86: system.def uda.def sysdat.dat
$(CODE_H86) bdos.obj: patch.cod
$(CODE_H86): err.def uda.fmt

bdos.obj: $(wildcard *.bdo) system.dat uda.cic xioscb.def
sup.h86 supnat.h86: $(wildcard *.sup) modtab.def xioscb.def fcb.def acb.def \
	enttab.def mem.def mpb.def clicb.def rsp.def pcb.def cmdh.def char.def \
	vccb.def basep.fmt lstk.fmt vec.fmt xiosdat.fmt
rtm.h86: $(wildcard *.rtm) s8087.lib modtab.def xioscb.def flg.def mem.def \
	mpb.def sync.def cmdh.def apb.def vccb.def vec.fmt xiosdat.fmt
cio.h86: $(wildcard *.cio) xioscb.def acb.def vccb.def char.def cmode.def cb.def
mem.h86: $(wildcard *.mem) mem.def mpb.def lstk.fmt

# Assemble the same modules with the native TMP personality selected.
supnat.a86: sup.a86
	sed 's/^native80 equ 0/native80 equ 1/' $< > $@

bdos.con: bdos.obj
	$(LINK86) $@=$< '[data[origin[0]]]'
	@cmdinfo $@

%.con: %.h86
	$(GENCMD) $<
	mv $(basename $@).cmd $@
	@cmdinfo $@

%.h86: %.a86
	$(ASM86) $<

%.obj: %.a86
	$(RASM86) $<

clean:
	rm -rf .xios
	rm -f xios/pcdisks.lib
	rm -f supnat.a86 rtmnat.a86
	rm -f *.obj *.h86 *.sym *.lst *.con *.cmd *.loc *.lnk *.lst


.PHONY: all clean
.DELETE_ON_ERROR:

# The shared disk definition remains in 128-byte records; P emits native
# 512-byte-sector DPBs. GENDEF owns the conversion, not the XIOS builder.
.PHONY: FORCE_GENDEF
FORCE_GENDEF:

../../commands/gendef/gendef.cmd: FORCE_GENDEF
	$(MAKE) -C ../../commands/gendef gendef.cmd

xios/pcdisks.lib: xios/pcdisks.def ../../commands/gendef/gendef.cmd Makefile
	cd xios && emu2 ../../../commands/gendef/gendef.cmd pcdisks '$$BCP'
