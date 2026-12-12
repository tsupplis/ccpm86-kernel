/* Directory services needed by INITDIR. The command opens one drive once
 * per process. The CCP/M backend owns the locks and saved sectors until
 * disk_close; the host fault tests supply the same interface. */
typedef unsigned char byte;
struct directory {
    unsigned slots, sector_bytes, sectors, extent_mask;
};

/* drive is zero-based (A = 0). Success returns NULL and a complete
 * snapshot. On failure the message has static lifetime and the caller
 * must still close to release resources acquired before the error. */
const char *disk_open(unsigned drive, struct directory *dir);
/* Return the failures from independent cleanup steps. write_attempted also
 * covers partial writes and rollback; only a successful rewrite implies
 * that the requested directory changes were completed. */
enum { CLOSE_QUEUE=1, CLOSE_RESET=2, CLOSE_DRIVE=4, CLOSE_MEMORY=8 };
unsigned disk_close(int *write_attempted);

/* Index from the first directory entry or physical directory sector.
 * Supply 32 writable bytes for a slot, dir.sector_bytes for a sector.
 * Reads always return pre-edit bytes, including after a write. */
void slot_read(unsigned index, byte *entry);
void sector_read_saved(unsigned index, byte *data);

/* Transfer one whole physical sector. Zero means success. On write error
 * even the failing sector can be partly changed; restore reads its saved
 * copy. The caller reports explicitly if any restoration also fails. */
int sector_write(unsigned index, byte *data);
int sector_restore(unsigned index);

/* Capacity includes the terminating NUL. Return length, or -1 on Ctrl-C.
 * Secret input suppresses character echo. say() adds no line ending. */
int read_line(char *text, int capacity, int secret);
void say(const char *text);
