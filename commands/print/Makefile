# PRINT — Aztec C, small-model CP/M-86 command.
CC=aztec43_acc
CFLAGS=-target=cpm86 -Ospeed -squeeze -I.
OBJECTS=main.o sqprint.o cpmif.o cpyucase.o cpmerr.o crlf.o fileopen.o firstch.o \
 getdrv.o getnum.o gettail.o issysfil.o itoa.o nextfcb.o okver.o parse.o \
 putfname.o readsect.o reverse.o tlex.o valid.o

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
all: print.cmd

print.cmd: $(OBJECTS)
	$(call aztec,-target=cpm86 -o $@ $(OBJECTS))

%.o: %.c Makefile $(wildcard *.h)
	$(call aztec,$(CFLAGS) -c -o $@ $<)

check: all
	cmdinfo print.cmd

clean:
	$(RM) $(OBJECTS) print.cmd
