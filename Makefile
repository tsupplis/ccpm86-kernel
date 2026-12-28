DISTDIR=dist
Y2KDISTZIP=y2k-dist.zip
DISKSZIP=disks.zip
DIST_DISKS=ccpm86.img ccpmnative.img ccpmtools.img ccpmext.img ccpmdev.img ccpmmaint.img ccpmdos.img ccpm86-1440.img ccpmnative-1440.img ccpmdev-1440.img
SOURCEDIST=$(DISTDIR)/ccpm86-source.tar.gz

.PHONY: all commands kernel media test dist source-dist clean
all: media

commands:
	$(MAKE) -C commands all

kernel: commands
	$(MAKE) -C kernel all

media: commands kernel
	$(MAKE) -C media all

# Tests may add fixtures, but must preserve built commands, kernels and boot
# disks. PL/I INITDIR and GENDEF can be built on demand outside the release.
SNAPSHOT = find commands kernel -type f \
    ! -path 'commands/*/tests/*' ! -path 'commands/initdir.pli/*' ! -path 'commands/gendef/*' \
    \( -name '*.cmd' -o -name '*.exe' -o -name '*.com' -o -name '*.hlp' \
    -o -name '*.bin' -o -name '*.con' -o -name '*.rsp' -o -name '*.sys' -o -name '*.img' \) \
    -exec cksum {} + | LC_ALL=C sort

# Packaging and interactive PCE sessions are independent of this suite.
test: commands
	@set -e; for file in Makefile $$(find commands kernel media tests -name Makefile); do \
		grep -Eq '^\.PHONY:.*[[:space:]]test([[:space:]]|$$)' "$$file" && \
		test "$$(grep -c '^test:' "$$file")" -eq 1 && \
		! grep -Eq '^(check([-: ]|$$)|test-)' "$$file" || \
		{ echo "$$file: expected one phony test target"; exit 1; }; \
	done
	@bad=$$(find commands kernel media tests tools -path '*/tests/work' -prune -o \
		\( -type d -name test -o -type f -name '*.py' ! -path 'tools/pack_*.py' ! -name 'test_*.py' \
		   -o -type f -name 'test_*.py' ! -path '*/tests/*' ! -path 'tests/*' \) -print); \
	test -z "$$bad" || { echo "Use tests/ and prefix Python tests with test_"; echo "$$bad"; exit 1; }
	$(MAKE) -C kernel test
	@mkdir -p tests/work
	@set -e; \
	trap '$(MAKE) -C tests clean || exit 1' EXIT; \
	before=$$($(SNAPSHOT)); \
	result=0; \
	$(MAKE) -C commands test && $(MAKE) -C tests && $(MAKE) -C tests test || result=$$?; \
	after=$$($(SNAPSHOT)); \
	if test "$$before" != "$$after"; then \
		echo "Test changed a build output or kernel disk"; \
		printf '%s\n' "$$before" > tests/work/before; \
		printf '%s\n' "$$after" | diff tests/work/before -; exit 1; \
	fi; \
	exit $$result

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
# Run release verification separately with make -C media test.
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
	$(MAKE) -C tests clean
	@set -e; for d in commands kernel media; do $(MAKE) -C $$d clean; done
	rm -rf $(DISTDIR) dist.zip $(Y2KDISTZIP) $(DISKSZIP) $(DIST_DISKS)
