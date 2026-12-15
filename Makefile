DISTDIR=dist
Y2KDISTZIP=y2k-dist.zip
DISKSZIP=disks.zip
DIST_DISKS=ccpm86.img ccpmnative.img ccpmtools.img ccpmext.img ccpmdev.img ccpmmaint.img ccpmdos.img ccpm86-1440.img ccpmnative-1440.img ccpmdev-1440.img
SOURCEDIST=$(DISTDIR)/ccpm86-source.tar.gz

.PHONY: all commands kernel media check check-pce check-paging test dist source-dist clean
all: media

commands:
	$(MAKE) -C commands all

kernel: commands
	$(MAKE) -C kernel all

media: commands kernel
	$(MAKE) -C media all

.PHONY: chkcpmfs-live-images
chkcpmfs-live-images: kernel
	$(MAKE) -C media boottrack.bin ccpm86.img ccpmtools.img

check: all
	python3 tools/test_sysgen.py kernel/sysgen/ccpm.sys kernel/sysgen/ccpm-native.sys
	$(MAKE) -C commands/disk check
	python3 tools/test_disk_xios_unit.py
	python3 tools/test_graphics_unit.py ccpm86
	$(MAKE) -C commands/sysdisk check
	$(MAKE) -C commands/batch check
	$(MAKE) -C commands/chkcpmfs check-bdos
	$(MAKE) -C media check-media

check-paging: all
	$(MAKE) -C media ccpm86base.img
	python3 tools/test_paging.py

check-pce: all
	$(MAKE) -C media check-pce

.PHONY: check-con check-rsp
check-con: all
	python3 -B tools/test_con.py

check-rsp: all
	python3 -B tools/test_rsp.py

test: all
	$(MAKE) -C media test

# Include tracked inputs and new sources, but no ignored build products.
# Skip deleted paths awaiting a commit.
source-dist:
	mkdir -p $(DISTDIR)
	@git ls-files --cached --others --exclude-standard | LC_ALL=C sort -u | \
	  while IFS= read -r source; do \
	    if test -f "$$source"; then \
	      printf '%s\n' "$$source"; \
	    fi; \
	  done > $(DISTDIR)/source-files.txt
	COPYFILE_DISABLE=1 tar -czf $(SOURCEDIST) -T $(DISTDIR)/source-files.txt

# Build first, then evaluate archive dependencies after the recursive builds.
# Validation is explicit through check/check-pce, not part of packaging.
dist: all
	$(MAKE) $(DISKSZIP) $(Y2KDISTZIP)

# Release artifacts live at the repository root.
$(DIST_DISKS): %: media/%
	cp $< $@

$(DISKSZIP): $(DIST_DISKS) LICENSE.md Makefile
	$(RM) $@
	COPYFILE_DISABLE=1 zip -X -j $@ $(DIST_DISKS) LICENSE.md

$(Y2KDISTZIP): commands/sdir/sdir.cmd commands/tod/tod.cmd \
    commands/date/date.cmd commands/show/show.cmd LICENSE.md Makefile
	$(RM) $@
	COPYFILE_DISABLE=1 zip -X -j $@ commands/sdir/sdir.cmd \
	  commands/tod/tod.cmd commands/date/date.cmd commands/show/show.cmd LICENSE.md

clean:
	@set -e; for d in commands kernel media; do $(MAKE) -C $$d clean; done
	rm -rf $(DISTDIR) dist.zip $(Y2KDISTZIP) $(DISKSZIP) $(DIST_DISKS)

.PHONY: check-wmenu
check-wmenu: all
	python3 tools/test_ccpm86_wmenu.py

.PHONY: check-window
check-window: all
	$(MAKE) -C commands/window check livetest.cmd
	python3 tools/test_ccpm86_wmenu.py
	python3 tools/test_ccpm86_wmenu.py ccpmnative.img

.PHONY: check-batch-live
check-batch-live: all
	python3 commands/batch/test/test_batch.py

# Same independent loader fixtures in CCP/M and CDOS; disposable PCE disks only.
.PHONY: check-exe
check-exe: all
	python3 tools/test_exe_header.py

# Enhanced EGA/VGA drawing; NASM fixtures and disposable PCE disks only.
.PHONY: check-graphics
check-graphics: all
	python3 tools/test_graphics_unit.py ccpm86
	python3 tools/test_ccpm86_graphics.py
	python3 tools/test_ccpm86_graphics.py ega
	python3 tools/test_ccpm86_graphics.py cga
	python3 tools/test_ccpm86_graphics.py egamono
	python3 tools/test_ccpm86_graphics.py hgc

# Raw floppy maintenance checks; live tests use disposable images only.
.PHONY: check-disk check-disk-live
check-disk:
	$(MAKE) -C commands/disk check

check-disk-live: all
	python3 tools/test_ccpm86_disk_commands_live.py

.PHONY: check-options
check-options: all
	python3 -B tools/test_option_combinations.py

.PHONY: check-text40
check-text40: all
	python3 tools/test_ccpm86_graphics.py cga text40
	python3 tools/test_ccpm86_graphics.py ega text40
	python3 tools/test_ccpm86_graphics.py vga text40
	python3 tools/test_ccpm86_graphics.py cga text40native
	python3 tools/test_ccpm86_graphics.py ega text40native
	python3 tools/test_ccpm86_graphics.py vga text40native

.PHONY: check-hercules
check-hercules: all
	python3 tools/test_graphics_unit.py ccpm86
	python3 tools/test_ccpm86_graphics.py hgc hercules
	python3 tools/test_ccpm86_graphics.py mda hercules
	python3 tools/test_ccpm86_graphics.py hgc
	python3 tools/test_ccpm86_graphics.py mda

.PHONY: check-stop check-stop-live
check-stop:
	$(MAKE) -C commands/stop check

check-stop-live: all
	$(MAKE) -C commands/stop check-live

# Execute built hard-disk capacity/addressing routines; no physical disks.
.PHONY: check-hd-capacity
check-hd-capacity: kernel
	$(MAKE) -C commands/hdmaint check
	python3 tools/test_hd_capacity.py
