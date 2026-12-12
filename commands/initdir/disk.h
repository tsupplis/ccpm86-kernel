/* Directory services needed by INITDIR. The command opens one drive once
 * per process. The CCP/M backend owns the disk and console locks until
 * disk_close; the host fault tests supply the same interface. */
typedef unsigned char byte;
struct directory {
    unsigned slots, sector_bytes, sectors, extent_mask;
};

/* drive is zero-based (A = 0). Success supplies the locked directory's
 * geometry. On failure the message has static lifetime and the caller
 * must still close to release resources acquired before the error. */
const char *disk_open(unsigned drive, struct directory *dir);
/* A failed write may have transferred bytes. Report every attempted
 * write so the caller can distinguish preflight from a partial conversion. */
enum { CLOSE_QUEUE=1, CLOSE_RESET=2, CLOSE_DRIVE=4 };
unsigned disk_close(int *write_attempted);

/* Transfer one complete physical sector at a directory-relative index.
 * Reads see the current on-disk contents. Zero means success. */
int sector_read(unsigned index, byte *data);
int sector_write(unsigned index, byte *data);

/* Capacity includes the terminating NUL. Return length, or -1 on Ctrl-C.
 * Secret input suppresses character echo. say() adds no line ending. */
int read_line(char *text, int capacity, int secret);
void say(const char *text);
