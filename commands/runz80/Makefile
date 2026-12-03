CC=aztec43_acc
CFLAGS=-squeeze -Ospeed -I. -D__CPM__
OBJS=runz80.o guest.o cmdtail.o zcore.o

.PHONY: all check check-live clean
.DELETE_ON_ERROR:
all: runz80.cmd

%.o: %.c Makefile
	$(CC) $(CFLAGS) -c -o $@ $<

zcore.o: zcore.asm Makefile
	$(CC) -squeeze -c -o $@ $<
runz80.o guest.o cmdtail.o: guest.h

runz80.cmd: $(OBJS)
	$(CC) -o $@ $(OBJS) $(CPM_LDFLAGS)
	cmdmod -t EXTRA -n 10000 -m 10000 $@ 2

check: all
	cmdinfo runz80.cmd

PCE ?= pce-ibmpc
check-live: all
	python3 -B tests/live.py --pce "$(PCE)" $(TEST_ARGS)

clean:
	rm -f $(OBJS) runz80.cmd tests/opcheck.o tests/oracle.o tests/step.o tests/opcheck.cmd

# Use the same handlers, returning at each instruction boundary for comparison.
.PHONY: check-cpu
check-cpu: tests/opcheck.cmd
	python3 -c 'import subprocess; r = subprocess.run(["emu2", "-c", "8088", "$<"], stdout=subprocess.PIPE, text=True, timeout=120, check=True); print(r.stdout, end=""); raise SystemExit("12896 instruction cases, 0 differences" not in r.stdout.splitlines())'

tests/step.o: zcore.asm
	$(CC) -squeeze -DSINGLE=1 -c -o $@ $<

tests/oracle.o: z80.c z80.h
	$(CC) $(CFLAGS) -Wc,-y512 -c -o $@ $<

tests/opcheck.o: tests/opcheck.c z80.h
	$(CC) $(CFLAGS) -c -o $@ $<

tests/opcheck.cmd: tests/opcheck.o tests/oracle.o tests/step.o
	$(CC) -o $@ $^ $(CPM_LDFLAGS)
	cmdmod -t EXTRA -n 10000 -m 10000 $@ 2

ZEX_DIR ?= ../../local/runz80-upstream/roms
ZEX_TIMEOUT ?= 86400
.PHONY: check-zex check-zexdoc check-zexall
check-zex: check-zexdoc check-zexall
check-zexdoc check-zexall: check-%: runz80.cmd
	python3 -B tests/zex.py $* "$(ZEX_DIR)/$*.cim" --pce "$(PCE)" --timeout "$(ZEX_TIMEOUT)"
