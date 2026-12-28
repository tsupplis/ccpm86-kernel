# Command builds are self-contained; stop at the first failed sub-build.
SUBDIRS=ver tod asm86 ddt86 submit chset initdir pip era sdir ed \
    set show date gencmd dir ren vcmode type help helphlp systat \
    genccpm asm80 hexcom dredix sysdisk run80 runz80 setdef dskmaint dform disk putget \
    function batch hdmaint print setup config window chkcpmfs stop fm

all clean:
	set -e; for d in $(SUBDIRS); do \
		$(MAKE) -C $$d $@; \
	done

# GENDEF is built on demand by CON. The PL/I INITDIR is a separate
# implementation. Exercise both without adding either to the release list.
test:
	@set -e; for d in $(SUBDIRS) gendef initdir.pli; do \
		echo "Testing commands/$$d"; \
		$(MAKE) -C $$d test; \
	done

.PHONY: all test clean
