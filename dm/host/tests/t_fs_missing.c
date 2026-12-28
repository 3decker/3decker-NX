// The files a game asked for and did not get (../fs_missing.h)
#include <stdlib.h>
#include "../fs_missing.h"
#define CHECK(c) do { if (!(c)) { printf("FAIL %d: %s\n", __LINE__, #c); return 1; } } while (0)
int main(void) {
    static fs_missing m = FS_MISSING_INIT; char t[2048], s[32];
    CHECK(!fs_missing_text(&m, t, sizeof t) && !t[0]);
    fs_missing_note(&m, "/data/user/0/app/x"); fs_missing_note(&m, NULL); fs_missing_note(&m, "nothing"); CHECK(!m.n);   // host paths stay out
    fs_missing_note(&m, "rom:/A/global.utoc"); fs_missing_note(&m, "rom:/A/b.pak"); fs_missing_note(&m, "rom:/A/global.utoc");
    CHECK(m.n == 2 && fs_missing_text(&m, t, sizeof t));
    CHECK(strstr(t, "2 different") && strstr(t, "[rom:/A/b.pak] [rom:/A/global.utoc]") && !strstr(t, "containers"));
    for (int i = 0; i < 20; i++) { snprintf(s, sizeof s, "rom:/%d.bin", i); fs_missing_note(&m, s); }
    CHECK(fs_missing_text(&m, t, sizeof t) && strstr(t, "[rom:/19.bin]") && strstr(t, "[rom:/12.bin]") && !strstr(t, "[rom:/11.bin]"));
    fs_container_note(&m, "rom:/P/pakchunk0.utoc"); fs_container_note(&m, "rom:/P/pakchunk0.ucas"); CHECK(m.nc == 1);
    CHECK(fs_missing_text(&m, t, sizeof t) && strstr(t, "containers opened: 1, the last: [pakchunk0.utoc]"));
    char lng[400]; memset(lng, 'a', sizeof lng); memcpy(lng, "rom:/", 5); strcpy(lng + 390, "/end.pak"); fs_missing_note(&m, lng);
    CHECK(fs_missing_text(&m, t, sizeof t) && strstr(t, "/end.pak]"));
    char few[20]; CHECK(fs_missing_text(&m, few, sizeof few) && strlen(few) == sizeof few - 1);   // never past the buffer
    printf("t_fs_missing: ok\n"); return 0;
}
