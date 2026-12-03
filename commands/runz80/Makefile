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

.PHONY: check-cpu
check-cpu:
	python3 -B tests/checkcpu.py --cc "$(CC)" $(if $(Z80_REF),--reference "$(Z80_REF)")

ZEX_DIR ?= ../../local/runz80-upstream/roms
ZEX_TIMEOUT ?= 86400
.PHONY: check-zex check-zexdoc check-zexall
check-zex: check-zexdoc check-zexall
check-zexdoc check-zexall: check-%: runz80.cmd
	python3 -B tests/zex.py $* "$(ZEX_DIR)/$*.cim" --pce "$(PCE)" --timeout "$(ZEX_TIMEOUT)"
