# CCP/M-86 integration inputs. The kernel supplies PC-MODE and native TMP.
export PYTHONPATH=$(CURDIR)/../tools
FIXTURES = work/os.img work/os-native.img work/data.img $(MENU_BOOTS) work/con.img
RESULTS = work/disk_xios_unit.ok work/dos_keys_unit.ok work/dos_keys.ok work/hd_capacity.ok work/con.ok work/rsp.ok work/paging.ok work/menu-files.ok
DISK_SIZES = 9
DISK_GEOMETRY = --sectors
VIDEO_PROFILE = ccpm86
VIDEO_SYMBOLS = ../kernel/con/xios.sym
LOAD_ERROR = Command error: Invalid or unreadable executable file
MENU_BOOTS = work/menu-os.img work/menu-os-native.img
MENU_DATA = work/data.img
MENU_OPTIONS = --first-window 0 --edit
RUN80_GUEST = 816/test_816_native.py
RUN80_INPUTS = 816/test_816.py $(COMMANDS)/setdef/setdef.cmd $(COMMANDS)/date/date.cmd \
    ../kernel/sysgen/ccpm.sys ../kernel/sysgen/ccpm-native.sys ../kernel/con/rtm.sym \
    ../kernel/con/xios.sym ../kernel/con/xiosnat.sym ../kernel/con/sup.sym ../kernel/con/supnat.sym

.PHONY: all test clean
include integration.mk

test: all $(RESULTS) $(SHARED)

# TYPE and SDIR are used by paging. DIR is installed in its private copy.
work/os.img: $(KERNEL)/os.img $(COMMANDS)/type/type.cmd $(COMMANDS)/sdir/sdir.cmd $(ORDER) $(ASSETS)/diskdefs Makefile integration.mk
	mkdir -p work
	$(PYTHON) $(ORDER) untwist $< work/os.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/os.raw $(abspath $(filter %.cmd,$^)) 0:
	$(PYTHON) $(ORDER) twist work/os.raw $@

work/os-native.img: $(KERNEL)/os-native.img
	mkdir -p work
	cp $< $@

work/data.img: $(KERNEL)/blank.raw $(COMMANDS)/window/wmenu.cmd $(COMMANDS)/window/window.cmd $(COMMANDS)/ver/ver.cmd $(ORDER) $(ASSETS)/diskdefs Makefile integration.mk
	mkdir -p work
	cp $< work/data.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/data.raw $(abspath $(filter %.cmd,$^)) 0:
	$(PYTHON) $(ORDER) twist work/data.raw $@

# WMENU overwrites the old snapshot. DIR emits the scrolling reference
# line only if one directory entry has the SYS attribute (dirm.plm).
work/menu-%.img: work/%.img $(ORDER) $(ASSETS)/diskdefs Makefile integration.mk
	$(PYTHON) $(ORDER) untwist $< $@.raw
	printf 'Previous snapshot\r\n\032' > $@.txt
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/$@.raw $(CURDIR)/$@.txt 0:WINDOW0.TXT
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/$@.raw $(CURDIR)/$@.txt 0:HIDDEN.TXT
	cd $(ASSETS) && cpmchattr -f ccpm86-320 $(CURDIR)/$@.raw s 0:HIDDEN.TXT
	cd $(ASSETS) && cpmls -f ccpm86-320 -A $(CURDIR)/$@.raw 0:hidden.txt | grep '^....s.... hidden.txt$$'
	$(PYTHON) $(ORDER) twist $@.raw $@

# Assemble the bounded console-input and memory fixtures once per build.
work/t.a86: concheck.a86 Makefile | work
	mkdir -p work
	cp $< $@
	unix2dos $@

work/t.cmd: work/t.a86
	cd work && cpm86_asm86 t.a86
	grep -E 'NUMBER OF ERRORS: +0\.' work/t.lst
	cd work && cpm86_gencmd t

work/con.img: $(KERNEL)/blank.raw work/t.cmd work/field.cmd $(ORDER) $(ASSETS)/diskdefs Makefile integration.mk
	cp $< work/con.raw
	cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/con.raw $(abspath $(filter %.cmd,$^)) 0:
	$(PYTHON) $(ORDER) twist work/con.raw $@

work/con.ok: work/con.img work/os-native.img
work/rsp.ok: test_exe_header.py ../kernel/rsp3/tests/exe_header.asm
work/disk_xios_unit.ok: ../kernel/con/xiosnat.con ../kernel/con/xiosnat.sym
work/dos_keys_unit.ok: ../kernel/rsp3/pctmp.rsp ../kernel/rsp3/pctmp.sym
work/dos_keys.ok: ../kernel/rsp3/tests/keys.asm
work/hd_capacity.ok: $(COMMANDS)/hdmaint/tests/test_check_capacity.py

# The menu must replace the old snapshot without leaving recovery files.
work/menu-files.ok: work/wmenu.ok
	@set -e; for image in $(MENU_BOOTS:.img=.saved); do \
	    $(PYTHON) $(ORDER) untwist "$$image" work/saved.raw; \
	    (cd $(ASSETS) && cpmcp -f ccpm86-320 $(CURDIR)/work/saved.raw 0:window0.txt $(CURDIR)/work/saved.txt); \
	    test -s work/saved.txt && ! grep -F 'Previous snapshot' work/saved.txt || exit 1; \
	    grep -q "$$(printf '\r')$$" work/saved.txt; \
	    (cd $(ASSETS) && cpmls -f ccpm86-320 $(CURDIR)/work/saved.raw) > work/list; \
	    if grep -iE 'window0\.[wb]\$$' work/list; then exit 1; fi; \
	done
	touch $@
