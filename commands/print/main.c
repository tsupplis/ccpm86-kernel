#include	"portab.h"
#include	"cpmfunc.h"

/* Aztec initializes the stack and data before calling Croot. PRINT reads
 * the original BDOS tail and does not use argc, argv or standard streams. */
Croot()
{
	main();
	p_termcpm();
}
