// make_dumps <dir> <title ID> [<MiB of data> [<main: an NSO file>]]: a made-up game for the PC program's tests (base.nsp, update.nsp, dlc.nsp and their prod.keys), written with the importer's own fixture
// (dm/peanuts/import/tests/nsp_fixture.h): keys made up here, no game data.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nximport.h"
#include "nx_internal.h"
#include "nsp_fixture.h"

static uint8_t *nso; static size_t nso_n;   // the module given, else a header alone (enough for the .nup; the packer needs a module)

static void exefs(FxSec *S, uint64_t tid) {   // main and a main.npdm that names the title (META @0, the offset of ACI0 @0x70, the title in it @0x10)
    uint8_t *hash = fx_bytes(0x200), npdm[0x200] = {0}; FxEnt e[2] = {0};
    if (!nso) { nso = calloc(1, nso_n = 0x100); if (!nso) abort(); memcpy(nso, "NSO0", 4); fx_fill(nso + 0x40, 32); }
    memcpy(npdm, "META", 4); npdm[0xC] = 7; /* 64-bit */ fx_w32(npdm + 0x70, 0x80); fx_w32(npdm + 0x74, 0x40); memcpy(npdm + 0x80, "ACI0", 4); fx_w64(npdm + 0x90, tid);
    strcpy(e[0].name, "main"); e[0].p = nso; e[0].n = nso_n; strcpy(e[1].name, "main.npdm"); e[1].p = npdm; e[1].n = sizeof npdm;
    memset(S, 0, sizeof *S); S->present = 1; S->fs_type = NX_FS_PFS0; S->crypt = 3; S->data_off = 0x200;
    fx_put(&S->body, hash, 0x200); free(hash); fx_fs0(e, 2, 0, &S->body); fx_hash_sec(S);
}

static void dump(const FxKeys *k, const char *dir, const char *name, uint64_t tid, uint64_t app, int kind, uint32_t ver, size_t size) {
    FxNca n; FxFile f[1]; FxBuf img = {0}; char path[1000];
    uint8_t *nacp = calloc(1, 0x4000); if (!nacp) abort();
    strcpy((char *)nacp, "Prueba Ñandú: Edición"); strcpy((char *)nacp + 0x200, "Fixture"); strcpy((char *)nacp + 0x3060, kind ? "1.2.0" : "1.0.0");
    FxCtl ctl = { nacp, 0x4000, { { NULL, NULL, 0 }, { NULL, NULL, 0 } } };
    memset(&n, 0, sizeof n); memset(f, 0, sizeof f);
    strcpy(f[0].path, "data/a.bin"); f[0].size = size; f[0].data = fx_bytes(size); f[0].base = -1;
    fx_romfs(f, 1, &img); exefs(&n.sec[0], app);
    FxSec *S = &n.sec[1]; S->present = 1; S->fs_type = NX_FS_ROMFS; S->crypt = 3; S->data_off = 0x1000;
    uint8_t *hash = fx_bytes(0x1000); fx_put(&S->body, hash, 0x1000); free(hash); fx_put(&S->body, img.p, img.n);
    snprintf(path, sizeof path, "%s/%s", dir, name);
    fx_title_ctl(k, path, tid, app, kind, ver, &n, 0, 0, 0, &ctl);
    free(nacp); free(img.p); free((void *)f[0].data); free(n.sec[0].body.p); free(n.sec[1].body.p);
}

int main(int argc, char **argv) {
    if (argc < 3 || argc > 5) return 2;
    FxKeys k; FxAddon dlc; char keys[1000]; uint64_t tid = strtoull(argv[2], NULL, 16); size_t mb = argc > 3 ? strtoull(argv[3], NULL, 10) : 1;
    if (argc > 4) {
        FILE *m = fopen(argv[4], "rb"); if (!m) return 2;
        fseek(m, 0, SEEK_END); nso_n = (size_t)ftell(m); rewind(m); nso = malloc(nso_n); if (!nso || fread(nso, 1, nso_n, m) != nso_n) return 2;
        fclose(m);
    }
    snprintf(keys, sizeof keys, "%s/prod.keys", argv[1]); fx_keys_make(&k, keys);
    dump(&k, argv[1], "base.nsp", tid, tid, 0, 0, mb << 20); dump(&k, argv[1], "update.nsp", tid + 0x800, tid, 1, 0x20000, mb << 20);
    fx_addon(&k, argv[1], "dlc", tid, 1, 0, 3, &dlc);
    return 0;
}
