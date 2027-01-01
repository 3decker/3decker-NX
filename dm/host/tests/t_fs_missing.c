// The last of its own files a game asked for and did not get (../fs_missing.h): what is kept, its limits, what a name may hold, and a reader with no lock beside four writers.
// Which opens get here is hle_fs.c's (dm/tools/tests/test_fs_missing.py runs that code)
#include <stdlib.h>
#include "../fs_missing.h"
#define CHECK(c) do { if (!(c)) { printf("FAIL %d: %s\n", __LINE__, #c); return 1; } } while (0)
static fs_missing g = FS_MISSING_INIT; static _Atomic int stop;
static void *writer(void *a) {   // each name is one letter repeated: a mix of two would show
    char r[300]; int id = (int)(intptr_t)a;
    for (int i = 0; i < 60000; i++) { size_t l = 1 + (size_t)(i * 7 + id) % 250; memset(r, 'a' + (i + id) % 26, l); r[l] = 0; fs_missing_note(&g, i & 1 ? "romfs:/" : "dlc:/", r); }
    atomic_fetch_add(&stop, 1); return NULL;
}
static int whole(char *t) {   // every name in the text is one of the writers'
    for (char *p = t, *e; *p; p = e) {
        e = strstr(p, " | "); size_t l = e ? (size_t)(e - p) : strlen(p), k = !strncmp(p, "romfs:/", 7) ? 7 : !strncmp(p, "dlc:/", 5) ? 5 : 0;
        if (!k || l >= FS_MISS_LEN) return 0;
        if (!strncmp(p + k, "...", 3)) k += 3;
        if (k >= l) return 0;
        for (size_t i = k; i < l; i++) if (p[i] != p[k]) return 0;
        e = e ? e + 3 : p + l;
    }
    return 1;
}
int main(void) {
    static fs_missing m = FS_MISSING_INIT; char t[FS_MISS_TEXT], s[32];
    CHECK(!fs_missing_text(&m, t, sizeof t) && !t[0]);
    fs_missing_note(&m, "romfs:/", ""); fs_missing_note(&m, "romfs:/", "///"); CHECK(!fs_missing_text(&m, t, sizeof t));   // a mount's root is no file
    fs_missing_note(&m, "romfs:/", "/A/global.utoc"); fs_missing_note(&m, "dlc:/", "//A\\b.pak");
    CHECK(fs_missing_text(&m, t, sizeof t) == strlen(t) && !strcmp(t, "dlc:/A/b.pak | romfs:/A/global.utoc"));
    fs_missing_note(&m, "romfs:/", "/A/global.utoc"); fs_missing_text(&m, t, sizeof t); CHECK(!strcmp(t, "romfs:/A/global.utoc | dlc:/A/b.pak"));   // asked for again: the newest, once
    for (int i = 0; i < 20; i++) { snprintf(s, sizeof s, "/%d.bin", i); fs_missing_note(&m, "romfs:/", s); }
    fs_missing_text(&m, t, sizeof t); CHECK(!strcmp(t, "romfs:/19.bin | romfs:/18.bin | romfs:/17.bin | romfs:/16.bin | romfs:/15.bin"));
    char lng[400]; memset(lng, 'a', sizeof lng); strcpy(lng + 390, "/end.pak"); fs_missing_note(&m, "romfs:/", lng);
    fs_missing_text(&m, t, sizeof t); char *bar = strstr(t, " | "); CHECK(bar && bar - t == FS_MISS_LEN - 1 && !strncmp(t, "romfs:/...aaa", 13) && !strncmp(bar - 8, "/end.pak", 8));   // the end names the file
    fs_missing_note(&m, "romfs:/", "/x\n[dm] CRASH | romfs:/y`<\xc3\xa9\x7f>\"z"); fs_missing_text(&m, t, sizeof t);   // no second line, no second name
    CHECK(!strncmp(t, "romfs:/x?[dm] CRASH ? romfs:/y????" "???z | romfs:/...", 50) && !strchr(t, '\n'));
    for (int i = 0; i < FS_MISS; i++) { lng[0] = (char)('0' + i); memset(lng + 1, 'b' + i, 389); fs_missing_note(&m, "romfs:/", lng); }
    CHECK(fs_missing_text(&m, t, sizeof t) == (FS_MISS_LEN - 1) * FS_MISS + 3 * (FS_MISS - 1));   // the most there is, and it fits
    char few[120]; CHECK(fs_missing_text(&m, few, sizeof few) == FS_MISS_LEN - 1 && !strchr(few, '|'));   // whole names only
    CHECK(!fs_missing_text(&m, few, 20) && !few[0]);
    pthread_mutex_lock(&m.mu); CHECK(fs_missing_text(&m, t, sizeof t)); pthread_mutex_unlock(&m.mu);   // as in a crash while another thread writes
    atomic_fetch_add(&m.f[0].seq, 1); size_t less = fs_missing_text(&m, t, sizeof t); CHECK(less == (FS_MISS_LEN - 1) * (FS_MISS - 1) + 3 * (FS_MISS - 2));   // the one half written stays out

    CHECK(!fs_container_text(&m, t, sizeof t));
    fs_container_note(&m, "rom:/P/pakchunk0.utoc"); fs_container_note(&m, "rom:/P/pakchunk0.ucas"); CHECK(m.nc == 1);
    CHECK(fs_container_text(&m, t, sizeof t) && !strcmp(t, "Unreal containers opened: 1, the last: [pakchunk0.utoc]"));

    pthread_t th[4]; long reads = 0;
    for (int i = 0; i < 4; i++) CHECK(!pthread_create(&th[i], NULL, writer, (void *)(intptr_t)i));
    while (atomic_load(&stop) < 4) { fs_missing_text(&g, t, sizeof t); CHECK(whole(t)); reads++; }
    for (int i = 0; i < 4; i++) pthread_join(th[i], NULL);
    CHECK(reads > 0 && fs_missing_text(&g, t, sizeof t) && whole(t));
    printf("t_fs_missing: ok\n"); return 0;
}
