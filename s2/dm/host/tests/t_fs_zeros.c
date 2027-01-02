// fs_zeros.h: six different files that begin with zeros are said to be damaged, fewer are not; other bad starts and the same file asked for again do not count
#include <assert.h>
#include <string.h>
#include "fs_zeros.h"
int main(void) {
    static fs_zeros z; const uint8_t zero[4] = {0}, other[4] = {1, 0, 0, 0}; char n[300];
    for (int i = 0; i < 40; i++) fs_zeros_note(&z, "content:/Tex/X.bntx.zs", other);
    assert(!fs_zeros_many(&z) && !atomic_load(&z.n));
    for (int i = 0; i < FS_ZEROS_MANY - 1; i++) { snprintf(n, sizeof n, "content:/Tex/%d.bntx.zs", i); for (int k = 0; k < 9; k++) fs_zeros_note(&z, n, zero); }
    assert(!fs_zeros_many(&z) && atomic_load(&z.n) == FS_ZEROS_MANY - 1);
    memset(n, 'a', 299); n[299] = 0; fs_zeros_note(&z, n, zero);
    assert(fs_zeros_many(&z) == FS_ZEROS_MANY && !strcmp(z.first, "content:/Tex/0.bntx.zs"));
    static fs_zeros l; fs_zeros_note(&l, n, zero); assert(strlen(l.first) == sizeof l.first - 1);
    return 0;
}
