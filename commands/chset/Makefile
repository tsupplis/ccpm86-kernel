# CHSET — Aztec C, small-model CP/M-86 command.
CC=aztec43_acc
CFLAGS=-target=cpm86 -Ospeed -squeeze -I.
OBJECTS=main.o chset.o function.o cpmif.o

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
all: chset.cmd

chset.cmd: $(OBJECTS)
	$(call aztec,-target=cpm86 -o $@ $(OBJECTS))

%.o: %.c Makefile $(wildcard *.h)
	$(call aztec,$(CFLAGS) -c -o $@ $<)

test/iochk.cmd: test/iochk.o function.o
	$(call aztec,-target=cpm86 -o $@ $^)

check: all test/iochk.cmd
	cmdinfo chset.cmd
	@output=$$(emu2 test/iochk.cmd) && printf '%s\n' "$$output" && \
	 printf '%s\n' "$$output" | tr -d '\r' | grep -Fxq 'CHSET I/O checks passed'

clean:
	$(RM) $(OBJECTS) chset.cmd test/iochk.o test/iochk.cmd
