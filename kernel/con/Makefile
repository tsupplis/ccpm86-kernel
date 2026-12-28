# CON — kernel module build.
# all builds local outputs; clean removes generated files.

ASM86=cpm86_asm86
GENCMD=cpm86_gencmd
RASM86=pcdev_rasm86
LINK86=pcdev_linkcmd
CMDMOD=pcdev_cmdmod
CMDINFO=pcdev_cmdinfo

SNIPPETS=bdos.con sup.con rtm.con cio.con sysdat.con xios.con xiosnat.con mem.con supnat.con

all: $(SNIPPETS)

# RASM86 resolves includes in its working directory. Stage each common
# include once and let each object own its remaining, disjoint inputs.
XIOS=.xios/xios
NATIVE=.xios/xiosnat

# RASM86 identifiers omit underscores. Only PC-MODE reads pcmode.lib.
$(XIOS)/mode.inc: pcmode.lib Makefile
	mkdir -p $(@D)
	sed -e 's/PCMODE_XIOS/PCMODEXIOS/g' \
	    -e 's/PCMODE_ENHANCED_KEYS/PCMODEENHANCEDKEYS/g' $< > $@

$(NATIVE)/mode.inc: Makefile
	mkdir -p $(@D)
	printf 'PCMODEXIOS equ 0\r\nPCMODEENHANCEDKEYS equ 0\r\n' > $@

$(XIOS)/shared.inc $(NATIVE)/shared.inc: xios/shared.inc Makefile
	mkdir -p $(@D)
	cp $< $@

MODULES=core.obj console.obj devices.obj
$(addprefix $(XIOS)/,$(MODULES)): $(XIOS)/mode.inc $(XIOS)/shared.inc
$(addprefix $(NATIVE)/,$(MODULES)): $(NATIVE)/mode.inc $(NATIVE)/shared.inc

$(XIOS)/core.obj $(NATIVE)/core.obj: xios/core.a86 xios/coreif.inc \
	xios/xsystem.lib xios/xservice.lib xios/xrtc.lib xios/xclock.lib xios/xinit.lib
$(XIOS)/console.obj $(NATIVE)/console.obj: xios/console.a86 xios/consif.inc \
	xios/xkey.lib xios/xinput.lib xios/xconout.lib xios/xpcmode.lib xios/egvideo.lib
$(XIOS)/devices.obj $(NATIVE)/devices.obj: xios/devices.a86 xios/devif.inc \
	xios/xdiskirq.lib xios/xdevice.lib xios/xfloppy.lib xios/xdiskraw.lib \
	xios/xhard.lib xios/pcdisks.lib

# DOS tools can report an error with a successful host exit status.
XIOS_ERRORS=ERROR NO:|SYNTAX ERROR|UNDEFINED|UNRESOLVED|NO FILE|OVERFLOW|UNABLE
$(addprefix $(XIOS)/,$(MODULES)) $(addprefix $(NATIVE)/,$(MODULES)): Makefile
	cp $(filter xios/%,$^) $(@D)/
	$(RM) $@
	cd $(@D) && $(RASM86) $(@F:.obj=.a86) '$$LO' > $(@F:.obj=.log) 2>&1
	@! grep -iE '$(XIOS_ERRORS)' $(@:.obj=.log)
	grep -E 'Number of errors: +0\.' $(@:.obj=.log)
	test -s $@

# One LINK86 invocation produces all three files. Core comes first because
# its header and entry jumps have fixed offsets in the single loaded group.
.xios/%/linked.con .xios/%/linked.sym .xios/%/linked.map: \
	.xios/%/core.obj .xios/%/console.obj .xios/%/devices.obj Makefile
	cd $(@D) && $(RM) linked.con linked.sym linked.map result.json
	cd $(@D) && $(LINK86) 'linked.con=core,console,devices[cod[ori[0]],dat[ori[0],max[0]],locals,map,hard8087]' > link.log 2>&1
	@! grep -iE '$(XIOS_ERRORS)' $(@D)/link.log
	cd $(@D) && test -s linked.con && test -s linked.sym && test -s linked.map

xios.sym: $(XIOS)/linked.sym
xios.map: $(XIOS)/linked.map
xiosnat.sym: $(NATIVE)/linked.sym
xiosnat.map: $(NATIVE)/linked.map
xios.sym xios.map xiosnat.sym xiosnat.map:
	cp $< $<.tmp
	mv $<.tmp $@

# HARD8087 keeps the NDP instructions. XIOS probes for hardware itself,
# so clear the required-coprocessor flag in the published copy only.
xios.con: $(XIOS)/linked.con xios.sym xios.map
xiosnat.con: $(NATIVE)/linked.con xiosnat.sym xiosnat.map
xios.con xiosnat.con:
	cp $< $<.tmp
	$(CMDMOD) -f 5=0 $<.tmp
	$(CMDINFO) $<.tmp
	mv $<.tmp $@

test: all xios.con xiosnat.con xios/abi.json tests/test_xios.py
	python3 -B tests/test_xios.py xios.con xios.sym xios.map
	python3 -B tests/test_xios.py xiosnat.con xiosnat.sym xiosnat.map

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
	rm -f xios.map xiosnat.map
	rm -f xios/pcdisks.lib
	rm -f supnat.a86 rtmnat.a86
	rm -f *.obj *.h86 *.sym *.lst *.con *.cmd *.loc *.lnk *.lst


.PHONY: all test clean
.DELETE_ON_ERROR:

# The shared disk definition remains in 128-byte records; P emits native
# 512-byte-sector DPBs. GENDEF owns the conversion, not the XIOS builder.
.PHONY: FORCE_GENDEF
FORCE_GENDEF:

# Approved exception B14. The kernel may invoke GENDEF to refresh
# its gendef.cmd tool before generating xios/pcdisks.lib.
../../commands/gendef/gendef.cmd: FORCE_GENDEF
	$(MAKE) -C ../../commands/gendef gendef.cmd

xios/pcdisks.lib: xios/pcdisks.def ../../commands/gendef/gendef.cmd Makefile
	cd xios && emu2 ../../../commands/gendef/gendef.cmd pcdisks '$$BCP'
