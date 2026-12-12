#include "win.h"

/* Enter before standard argument processing so WINDOW sees the raw tail. */
void Croot(void)
{
    main();
    bdos(0, 0);
}
