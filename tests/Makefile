# Cross-component cases. Only the media suite boots the release images.
PCE ?= pce-ibmpc
PYTHON = python3 -B
KERNEL ?= ../kernel/tests/work
COMMANDS ?= ../commands
ASSETS ?= ../media
ORDER ?= ../tools/pack_floppy_order.py
export TMPDIR=$(CURDIR)/work
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=$(CURDIR)/../tools
export PYTHONOPTIMIZE=0

.PHONY: all test clean
.DELETE_ON_ERROR:
all: work/os.img work/os-native.img work/data.img work/menu-os.img work/menu-os-native.img work/con.img

# TYPE and SDIR are used by paging. DIR is installed in its private copy.
work/os.img: $(KERNEL)/os.img $(COMMANDS)/type/type.cmd $(COMMANDS)/sdir/sdir.cmd $(ORDER) Makefile
	mkdir -p work
	$(PYTHON) $(ORDER) untwist $< work/os.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/os.raw $(abspath $(filter %.cmd,$^)) 0:
	$(PYTHON) $(ORDER) twist work/os.raw $@

work/os-native.img: $(KERNEL)/os-native.img
	mkdir -p work
	cp $< $@

work/data.img: $(KERNEL)/blank.raw $(COMMANDS)/window/wmenu.cmd $(COMMANDS)/window/window.cmd $(COMMANDS)/ver/ver.cmd $(ORDER) Makefile
	mkdir -p work
	cp $< work/data.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/data.raw $(abspath $(filter %.cmd,$^)) 0:
	$(PYTHON) $(ORDER) twist work/data.raw $@

# WMENU overwrites the old snapshot. DIR emits the scrolling reference
# line only if one directory entry has the SYS attribute (dirm.plm).
work/menu-%.img: work/%.img $(ORDER) Makefile
	$(PYTHON) $(ORDER) untwist $< $@.raw
	printf 'Previous snapshot\r\n\032' > $@.txt
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/$@.raw $(CURDIR)/$@.txt 0:WINDOW0.TXT
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/$@.raw $(CURDIR)/$@.txt 0:HIDDEN.TXT
	cd $(ASSETS) && cpmchattr -f ccpm86-320 $(CURDIR)/$@.raw s 0:HIDDEN.TXT
	cd $(ASSETS) && cpmls -f ccpm86-320 -A $(CURDIR)/$@.raw 0:hidden.txt | grep '^....s.... hidden.txt$$'
	$(PYTHON) $(ORDER) twist $@.raw $@

# Assemble the bounded console-input and memory fixtures once per build.
work/t.a86: concheck.a86
	mkdir -p work
	cp $< $@
	unix2dos $@

work/field.a86: field.a86
	mkdir -p work
	cp $< $@
	unix2dos $@

work/%.cmd: work/%.a86
	cd work && cpm86_asm86 $*.a86
	grep -E 'NUMBER OF ERRORS: +0\.' work/$*.lst
	cd work && cpm86_gencmd $*

work/con.img: $(KERNEL)/blank.raw work/t.cmd work/field.cmd $(ORDER) Makefile
	cp $< work/con.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/con.raw $(abspath $(filter %.cmd,$^)) 0:
	$(PYTHON) $(ORDER) twist work/con.raw $@

# RUN80 uses the unmodified kernels. The diagnostic 816 build stays separate.
RUN80_GUEST = 816/test_816_native.py
RUN80_INPUTS = 816/test_816.py $(COMMANDS)/setdef/setdef.cmd $(COMMANDS)/date/date.cmd \
    ../kernel/sysgen/ccpm.sys ../kernel/sysgen/ccpm-native.sys ../kernel/con/rtm.sym \
    ../kernel/con/xios.sym ../kernel/con/xiosnat.sym ../kernel/con/sup.sym ../kernel/con/supnat.sym

.PHONY: FORCE
FORCE:

include 816/run80.mk

test: all work/processors.ok
	$(PYTHON) test_disk_xios_unit.py
	$(PYTHON) test_graphics_unit.py ccpm86
	$(PYTHON) test_hd_capacity.py
	$(PYTHON) test_con.py
	$(PYTHON) test_rsp.py
	$(PYTHON) test_paging.py
	$(PYTHON) test_ccpm86_wmenu.py
	$(PYTHON) test_ccpm86_wmenu.py os-native.img
	$(PYTHON) test_exe_header.py
	$(PYTHON) test_ccpm86_disk_commands_live.py
	$(PYTHON) test_option_combinations.py
	@set -e; for display in vga ega cga egamono hgc mda; do \
		$(PYTHON) test_ccpm86_graphics.py $$display; \
	done
	@set -e; for mode in text40 text40native; do \
		for display in cga ega vga; do $(PYTHON) test_ccpm86_graphics.py $$display $$mode; done; \
	done
	$(PYTHON) test_ccpm86_graphics.py hgc hercules
	$(PYTHON) test_ccpm86_graphics.py mda hercules

clean:
	$(RM) -r work
