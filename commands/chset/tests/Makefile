CC=aztec43_acc
FLAGS=-target=cpm86 -Ospeed -squeeze -I.
.PHONY: all test clean
.DELETE_ON_ERROR:
all: work/iochk.cmd

work/iochk.o: iochk.c ../cpmfunc.h ../portab.h Makefile
	mkdir -p work
	cd .. && $(CC) $(FLAGS) -c -o tests/$@ tests/$<

work/iochk.cmd: work/iochk.o ../function.o
	cd .. && $(CC) -target=cpm86 -o tests/$@ tests/$< function.o

test: all
	cmdinfo ../chset.cmd
	cd work && emu2 iochk.cmd > result.out
	tr -d '\r' < work/result.out | grep -Fx 'CHSET I/O checks passed' || { cat work/result.out; exit 1; }

clean:
	$(RM) -r work
