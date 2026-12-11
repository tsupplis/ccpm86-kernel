# Command builds are self-contained; stop at the first failed sub-build.
SUBDIRS=ver tod asm86 ddt86 submit chset initdir pip era sdir ed \
    set show date gencmd dir ren vcmode type help helphlp systat \
    genccpm asm80 hexcom dredix sysdisk run80 runz80 setdef dskmaint dform disk putget \
    function batch hdmaint print setup config window chkcpmfs stop fm

all check clean:
	set -e; for d in $(SUBDIRS); do \
		$(MAKE) -C $$d $@; \
	done

.PHONY: all check clean
