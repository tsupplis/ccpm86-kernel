# WINDOW — Aztec C, small-model CP/M-86 command.
CC=aztec43_acc
CFLAGS=-target=cpm86 -Ospeed -squeeze -I.
# Heap-free commands need a 2 KiB stack. LN raises the 80h-paragraph
# maximum to the linked DATA minimum, including static storage.
LDFLAGS=-Wl,-S800 -Wl,-X80
HOSTCC=cc
TOOLS=window.cmd wmenu.cmd
OBJECTS=start.o win.o format.o xios.o

# Aztec can return success after a warning. Check compiler, assembler and
# linker output while preserving diagnostics and tool failures.
define aztec
@echo "$(CC) $(1)"
@output=$$($(CC) $(1) 2>&1); status=$$?; \
 printf '%s\n' "$$output" | awk '{print} tolower($$0) ~ /(^|[ :])warning([ :]|$$)/ {warn=1} END {exit warn}'; \
 test $$? -eq 0 && test $$status -eq 0
endef

.PHONY: all check clean
.DELETE_ON_ERROR:
all: $(TOOLS)

window.cmd: window.o command.o $(OBJECTS)
wmenu.cmd: wmenu.o $(OBJECTS)
livetest.cmd: livetest.o command.o $(OBJECTS)

$(TOOLS) livetest.cmd: Makefile
	$(call aztec,-target=cpm86 $(LDFLAGS) -o $@ $(filter %.o,$^))

%.o: %.c Makefile $(wildcard *.h)
	$(call aztec,$(CFLAGS) -c -o $@ $<)

%.o: %.asm Makefile
	$(call aztec,-target=cpm86 -c -o $@ $<)

check: all
	@set -e; for file in $(TOOLS); do cmdinfo $$file; done
	$(HOSTCC) -std=gnu89 -DHOST_TEST -Wno-int-conversion -Wno-deprecated-non-prototype win.c command.c hostcheck.c -o hostcheck
	./hostcheck

clean:
	$(RM) $(OBJECTS) $(TOOLS) window.o command.o wmenu.o livetest.o livetest.cmd hostcheck
