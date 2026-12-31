// Calls the compressor inside a built CPython module for the phone, without Python or Android's linker: a static arm64 program that maps the module's segments,
// relocates them against its own C library and runs zstd / xz / SHA-256 by their symbols (test_ondevice_pymods.py, under qemu on a PC).
// Usage: t_pymods <zstd|zstd-chunks|unzstd|xz|unxz|sha256|sha256-plain> <module.so> <input> <level> <output>
#include <elf.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/auxv.h>
#include <sys/mman.h>
#include <sys/system_properties.h>

#define DIE(...) do { fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); exit(1); } while (0)

static void unexpected(void) { DIE("the module called an import this program does not give"); }
static unsigned long no_auxv(unsigned long k) { (void)k; return 0; }   // a CPU without the instructions

static uint8_t *file, *base;
static int plain;

static void *import(const char *n)
{
#define I(f) if (!strcmp(n, #f)) return (void *)f;
    I(malloc) I(calloc) I(free) I(memcpy) I(memmove) I(memset) I(memcmp) I(strncmp) I(qsort) I(clock) I(fprintf) I(fputc) I(fwrite) I(fflush) I(__system_property_get)
    if (!strcmp(n, "getauxval")) return plain ? (void *)no_auxv : (void *)getauxval;
    if (!strcmp(n, "stderr")) return &stderr;
    return NULL;
}

static Elf64_Shdr *section(uint32_t type)
{
    Elf64_Ehdr *e = (void *)file; Elf64_Shdr *s = (void *)(file + e->e_shoff);
    for (int i = 0; i < e->e_shnum; i++) if (s[i].sh_type == type) return &s[i];
    return NULL;
}

static void load(const char *path)
{
    FILE *f = fopen(path, "rb"); if (!f) DIE("%s: not found", path);
    fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f);
    file = malloc(n); if (fread(file, 1, n, f) != (size_t)n) DIE("short read"); fclose(f);
    Elf64_Ehdr *e = (void *)file; Elf64_Phdr *p = (void *)(file + e->e_phoff);
    size_t span = 0;
    for (int i = 0; i < e->e_phnum; i++) if (p[i].p_type == PT_LOAD && p[i].p_vaddr + p[i].p_memsz > span) span = p[i].p_vaddr + p[i].p_memsz;
    base = mmap(NULL, span, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); if (base == MAP_FAILED) DIE("mmap");
    for (int i = 0; i < e->e_phnum; i++) if (p[i].p_type == PT_LOAD) memcpy(base + p[i].p_vaddr, file + p[i].p_offset, p[i].p_filesz);
    Elf64_Shdr *s = (void *)(file + e->e_shoff);
    for (int i = 0; i < e->e_shnum; i++) {
        if (s[i].sh_type != SHT_RELA) continue;
        Elf64_Rela *r = (void *)(file + s[i].sh_offset); Elf64_Sym *syms = (void *)(file + s[s[i].sh_link].sh_offset);
        const char *str = (char *)file + s[s[s[i].sh_link].sh_link].sh_offset;
        for (size_t k = 0; k < s[i].sh_size / sizeof *r; k++) {
            uint32_t type = ELF64_R_TYPE(r[k].r_info); Elf64_Sym *y = &syms[ELF64_R_SYM(r[k].r_info)]; uintptr_t v;
            if (type == R_AARCH64_RELATIVE) v = (uintptr_t)base + r[k].r_addend;
            else if (type == R_AARCH64_GLOB_DAT || type == R_AARCH64_JUMP_SLOT || type == R_AARCH64_ABS64) {
                if (y->st_shndx != SHN_UNDEF) v = (uintptr_t)base + y->st_value + r[k].r_addend;
                else {
                    v = (uintptr_t)import(str + y->st_name);
                    if (!v && ELF64_ST_BIND(y->st_info) != STB_WEAK) v = (uintptr_t)unexpected;
                    if (v) v += r[k].r_addend;
                }
            } else DIE("relocation %u", type);
            memcpy(base + r[k].r_offset, &v, sizeof v);
        }
    }
    __builtin___clear_cache((char *)base, (char *)base + span);
}

static void *sym(const char *name)
{
    Elf64_Shdr *s = (void *)(file + ((Elf64_Ehdr *)file)->e_shoff), *t = section(SHT_SYMTAB);
    if (!t) t = section(SHT_DYNSYM);
    Elf64_Sym *y = (void *)(file + t->sh_offset); const char *str = (char *)file + s[t->sh_link].sh_offset;
    for (size_t i = 0; i < t->sh_size / sizeof *y; i++) if (y[i].st_shndx != SHN_UNDEF && !strcmp(str + y[i].st_name, name)) return base + y[i].st_value;
    DIE("no symbol %s", name);
}
#define FN(ret, var, name, ...) ret (*var)(__VA_ARGS__) = (ret (*)(__VA_ARGS__))sym(name)

typedef struct { const uint8_t *src; size_t size, pos; } zin;
typedef struct { uint8_t *dst; size_t size, pos; } zout;

static size_t run_zstd(const char *mode, const uint8_t *in, size_t n, int level, uint8_t *out, size_t cap)
{
    zout o = {out, cap, 0};
    if (!strcmp(mode, "unzstd")) {
        FN(void *, make, "ZSTD_createDCtx", void);
        FN(size_t, dec, "ZSTD_decompressStream", void *, zout *, zin *);
        void *d = make(); zin i = {in, n, 0}; size_t r = 1;
        while (i.pos < i.size || r) { size_t a = i.pos, b = o.pos; r = dec(d, &o, &i); if ((int64_t)r < 0 || (a == i.pos && b == o.pos)) break; }
        if (r) DIE("zstd: not decompressed");
        return o.pos;
    }
    FN(void *, make, "ZSTD_createCCtx", void);
    FN(size_t, set, "ZSTD_CCtx_setParameter", void *, int, int);
    FN(size_t, comp, "ZSTD_compressStream2", void *, zout *, zin *, int);
    void *c = make(); if ((int64_t)set(c, 100 /* ZSTD_c_compressionLevel */, level) < 0) DIE("zstd level");
    // as compression.zstd: compress() gives it all with ZSTD_e_end; a ZstdFile writes pieces with ZSTD_e_continue, then ends
    size_t step = !strcmp(mode, "zstd-chunks") ? 65536 : n + 1, at = 0;
    for (;;) {
        size_t len = n - at < step ? n - at : step; zin i = {in + at, len, 0}; int end = at + len == n && step > n ? 2 : 0;
        if (!len && !end) end = 2;
        size_t r;
        do { r = comp(c, &o, &i, end); if ((int64_t)r < 0) DIE("zstd: compression failed"); } while (end ? r != 0 : i.pos < i.size);
        at += len;
        if (end) return o.pos;
    }
}

typedef struct { const uint8_t *next_in; size_t avail_in; uint64_t total_in; uint8_t *next_out; size_t avail_out; uint64_t total_out; uint64_t rest[24]; } lzs;

static size_t run_xz(const char *mode, const uint8_t *in, size_t n, int level, uint8_t *out, size_t cap)
{
    lzs s = {0}; FN(int, code, "lzma_code", lzs *, int); FN(void, end, "lzma_end", lzs *);
    if (!strcmp(mode, "unxz")) { FN(int, init, "lzma_auto_decoder", lzs *, uint64_t, uint32_t); if (init(&s, UINT64_MAX, 0)) DIE("lzma decoder"); }
    else { FN(int, init, "lzma_easy_encoder", lzs *, uint32_t, int); if (init(&s, level, 4 /* LZMA_CHECK_CRC64 */)) DIE("lzma encoder"); }
    s.next_in = in; s.avail_in = n; s.next_out = out; s.avail_out = cap;
    int r; do r = code(&s, 3 /* LZMA_FINISH */); while (r == 0);
    if (r != 1 /* LZMA_STREAM_END */) DIE("lzma: %d", r);
    end(&s);
    return cap - s.avail_out;
}

static size_t run_sha256(const uint8_t *in, size_t n, uint8_t *out)
{
#define H "_Py_LibHacl_Hacl_Hash_SHA2_"
    FN(void *, make, H "malloc_256", void); FN(int, update, H "update_256", void *, const uint8_t *, uint32_t);
    FN(void, digest, H "digest_256", void *, uint8_t *);
    void *s = make();
    for (size_t at = 0, k = 1; at < n; at += k, k = k * 3 + 1) { size_t len = n - at < k ? n - at : k; update(s, in + at, len); }   // pieces of uneven sizes, unaligned
    digest(s, out);
    return 32;
}

int main(int argc, char **argv)
{
    if (argc != 6) DIE("usage: t_pymods <mode> <module.so> <input> <level> <output>");
    const char *mode = argv[1]; plain = !strcmp(mode, "sha256-plain");
    FILE *f = fopen(argv[3], "rb"); if (!f) DIE("no input");
    fseek(f, 0, SEEK_END); size_t n = ftell(f); rewind(f);
    uint8_t *in = malloc(n + 1); if (fread(in, 1, n, f) != n) DIE("short read"); fclose(f);
    load(argv[2]);
    size_t cap = 64u << 20, len; uint8_t *out = malloc(cap);
    if (strstr(mode, "zstd")) len = run_zstd(mode, in, n, atoi(argv[4]), out, cap);
    else if (strstr(mode, "xz")) len = run_xz(mode, in, n, atoi(argv[4]), out, cap);
    else len = run_sha256(in, n, out);
    f = fopen(argv[5], "wb"); if (!f || fwrite(out, 1, len, f) != len) DIE("cannot write"); fclose(f);
    return 0;
}
