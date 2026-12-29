#include "generic_profile.h"
#include "game_rt.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct generic_profile dm_generic;
int dm_generic_render_cond;

void generic_render_configure(const char *value) {
    // Honoured in every game: 2 draws what no recorded report decides, so a pair somebody else writes hides nothing.
    dm_generic_render_cond = !value || !strcmp(value, "2") ? 2 : !strcmp(value, "1");
    if (!dm_rt.named) dm_rt.render_cond = dm_generic_render_cond;   // 3DECKER-NX: a named profile keeps its own render_cond
}

// Match profile_guess.load_order and the module names accepted by the ExeFS survey.
static int read_modules(struct generic_profile *p, char *list) {
    char *save = NULL;
    int previous = -1;
    for (char *name = strtok_r(list, " ", &save); name; name = strtok_r(NULL, " ", &save)) {
        if (p->nmodules == DM_GENERIC_MAX_MODULES || strlen(name) >= sizeof p->modules[0]) return 0;
        if (p->nmodules && !strcmp(p->modules[p->nmodules - 1], "sdk")) return 0;
        if (!p->nmodules) {
            if (strcmp(name, "main")) return 0;
        } else if (strcmp(name, "sdk")) {
            if (strncmp(name, "subsdk", 6) || strlen(name) != 7 || name[6] < '0' || name[6] > '9') return 0;
            int index = name[6] - '0';
            if (index <= previous) return 0;
            previous = index;
        }
        strcpy(p->modules[p->nmodules++], name);
    }
    return p->nmodules > 0;
}

static int read_size(const char *s, uint64_t *out) {
    int hex = !strncmp(s, "0x", 2) || !strncmp(s, "0X", 2);
    const char *digits = hex ? s + 2 : s;
    if (!*digits || digits[strspn(digits, hex ? "0123456789abcdefABCDEF" : "0123456789")]) return 0;
    errno = 0;
    *out = strtoull(digits, NULL, hex ? 16 : 10);
    return !errno;
}

// game.tsv has one surveyed version with the display string and a build ID for each loaded NSO.
// pack.tsv records the same version and NSOs without the display string.
static int read_build(struct generic_profile *p, char *value, const char *expected) {
    char *display = strchr(value, '\t');
    if (!display) return 0;
    *display++ = 0;
    char *modules = strchr(display, '\t');
    if (!modules) return 0;
    *modules++ = 0;
    size_t len = strlen(value);
    if (strncmp(expected, value, len) || expected[len] != '\t' || strcmp(expected + len + 1, modules)) return 0;
    snprintf(p->display, sizeof p->display, "%s", strcmp(display, "?") ? display : "");   // "?": the survey found no control data
    int n = 0;
    char *save = NULL;
    for (char *field = strtok_r(modules, "\t", &save); field; field = strtok_r(NULL, "\t", &save)) {
        char *id = strchr(field, '=');
        if (!id || n >= p->nmodules) return 0;
        *id++ = 0;
        if (strcmp(field, p->modules[n]) || strlen(id) != 32 || strspn(id, "0123456789abcdef") != 32) return 0;
        strcpy(p->builds[n++], id);
    }
    return n == p->nmodules;
}

static const char *parse(struct generic_profile *p, char *data, const char *title, const char *pack_modules, const char *pack_build) {
    enum { TITLE, PROGRAM, MODULES, RESERVE, ALIAS, STACK, POOL, SYS_RESOURCE, USED, OPMODE, BUILD, PROVISIONAL, GRAPHICS, KEY_SKIP };
    const char *const keys[] = {"title_id", "program_id", "modules", "mem_reserve", "mem_alias",
                                "mem_stack", "app_pool", "sys_resource", "mem_used", "op_mode", "build", "provisional", "graphics", "shader_key_skip"};
    uint64_t *const sizes[] = {&p->reserve, &p->alias, &p->stack, &p->pool, &p->sys_resource, &p->used};
    unsigned seen = 0;
    char *build = NULL;
    p->used = UINT64_C(64) << 20; // game.py's default when the rewrite fits in 64 MiB
    p->console = 1;
    char *save = NULL;
    for (char *line = strtok_r(data, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        line[strcspn(line, "\r")] = 0;
        char *value = strchr(line, '\t');
        if (!value) continue;
        *value++ = 0;
        unsigned k = 0;
        while (k < sizeof keys / sizeof *keys && strcmp(line, keys[k])) k++;
        if (k == sizeof keys / sizeof *keys) continue;
        if (seen & (1u << k)) return "duplicate runtime setting in game.tsv";
        seen |= 1u << k;
        switch (k) {
        case TITLE:
        case PROGRAM:
            if (strcmp(value, title)) return "the generated profile belongs to a different title";
            break;
        case MODULES:
            if (strcmp(value, pack_modules) || !read_modules(p, value)) return "invalid or mismatched module list";
            break;
        case BUILD:
            build = value;
            break;
        case PROVISIONAL:
            if (strcmp(value, "1")) return "game.tsv is not a generated profile";
            break;
        case GRAPHICS:
            // The split can discover NVN while the surveyed renderer is still unknown.
            if (strcmp(value, "nvn") && strcmp(value, "vulkan") && strcmp(value, "gl") && !(getenv("DM_OODLE_SERVE") && !strcmp(value, "unknown")))
                return "this generated profile requires another graphics interface";
            break;
        case OPMODE:
            if (strcmp(value, "console") && strcmp(value, "handheld")) return "invalid operation mode in game.tsv";
            p->console = !strcmp(value, "console");
            break;
        case KEY_SKIP:
            // The split wrote its shader keys with this range as zeros. Another range would miss every shader.
            if (strcmp(value, "0x770+0x78")) return "invalid shader key range in game.tsv";
            p->key_skip = 1;
            break;
        default:
            if (!read_size(value, sizes[k - RESERVE])) return "invalid memory size in game.tsv";
        }
    }
    unsigned required = ((1u << USED) - 1) | (1u << BUILD) | (1u << PROVISIONAL) | (1u << GRAPHICS);
    if ((seen & required) != required) return "game.tsv is missing a required runtime setting";
    if (!read_build(p, build, pack_build)) return "the profile version or module builds differ from the pack";
    // The survey's largest address layout is 64 GiB of alias memory plus the other regions.
    // Sizes are bounded before adding, and all region boundaries work on 4 KiB and 16 KiB Android.
    const uint64_t gib = UINT64_C(1) << 30;
    if (!p->alias || !p->stack || p->reserve > 128 * gib || p->alias >= p->reserve || p->stack >= p->reserve ||
        ((p->reserve | p->alias | p->stack) & 0x3fff) ||
        p->alias + p->stack + (UINT64_C(256) << 20) >= p->reserve)
        return "invalid guest address-space partition in game.tsv";
    if (!p->used || p->used >= p->pool || p->pool > 16 * gib ||
        p->sys_resource > UINT32_MAX || (p->sys_resource & 0xfff))
        return "invalid application pool or system resource size in game.tsv";
    strcpy(p->title_id, title);
    p->program_id = strtoull(title, NULL, 16);
    return NULL;
}

const char *generic_profile_read(struct generic_profile *out, const char *path,
                                 const char *title, const char *pack_modules, const char *pack_build) {
    if (strlen(title) != 16 || (strncmp(title, "0100", 4) && strncmp(title, "0400", 4)) || strspn(title, "0123456789ABCDEF") != 16)
        return "invalid selected title ID";
    FILE *f = fopen(path, "rb");
    if (!f) return "the pack is missing its generated game.tsv";
    enum { LIMIT = 128 * 1024 };
    char *data = malloc(LIMIT + 1);
    if (!data) { fclose(f); return "out of memory reading game.tsv"; }
    size_t size = fread(data, 1, LIMIT + 1, f);
    int invalid = ferror(f) || size > LIMIT || memchr(data, 0, size);
    fclose(f);
    struct generic_profile next;
    memset(&next, 0, sizeof next);
    const char *error = "invalid or oversized game.tsv";
    if (!invalid) {
        data[size] = 0;
        error = parse(&next, data, title, pack_modules, pack_build);
    }
    free(data);
    if (!error) memcpy(out, &next, sizeof next);
    return error;
}

// 3DECKER-NX: the generated profile's identity, memory, operation mode and modules into dm_rt (the DM_GAME_* names the host reads); everything else stays the defaults
void dm_rt_take_generic(const struct generic_profile *p) {
    memcpy(dm_rt.id, p->title_id, sizeof dm_rt.id);
    dm_rt.program_id = p->program_id;
    dm_rt.mem_reserve = p->reserve; dm_rt.mem_alias = p->alias; dm_rt.mem_stack = p->stack; dm_rt.app_pool = p->pool; dm_rt.mem_used = p->used;
    dm_rt.sys_resource = p->sys_resource; dm_rt.core_mask = 7;   // a generated profile has no core_mask key: cores 0-2
    dm_rt.opmode = p->console;
    dm_rt.nmod = p->nmodules;
    for (int i = 0; i < p->nmodules && i < DM_RT_MAX_MODULES; i++) dm_rt.modules[i] = p->modules[i];
    if (p->key_skip) { dm_rt.shader_key_skip_off = 0x770; dm_rt.shader_key_skip_len = 0x78; }   // the split wrote its shader keys with this range as zeros
    dm_rt.render_cond = dm_generic_render_cond;
    dm_rt.generated = 1;
}

#ifdef __ANDROID__
#include <jni.h>

// 3DECKER-NX: a named profile on the shared host (Native.load): its data folder (game.py hostprofile; the APK's assets/hostprofile/<title ID>, copied out by the Java side).
// Before readiness and the host's start, once a process; the same title again is a no-op
JNIEXPORT jstring JNICALL Java_dev_nxnative_android_s2_Native_configureNamed(JNIEnv *env, jclass cls, jstring id, jstring dir) {
    (void)cls;
    const char *title = (*env)->GetStringUTFChars(env, id, NULL);
    if (!title) return NULL;
    const char *folder = (*env)->GetStringUTFChars(env, dir, NULL);
    const char *error = NULL;
    if (!folder) error = "out of memory";
    else if (dm_rt.generated) error = "this process runs a generated profile";
    else if (dm_rt.named) { if (strcmp(dm_rt.id, title)) error = "this process runs another named profile"; }
    else error = dm_rt_load_named(title, folder);
    if (folder) (*env)->ReleaseStringUTFChars(env, dir, folder);
    (*env)->ReleaseStringUTFChars(env, id, title);
    return error ? (*env)->NewStringUTF(env, error) : NULL;
}

// Called on the activity thread before readiness and before starting nxhost_main.
// Readiness can return to start() a second time. Publish once, and reject a changed pack.
JNIEXPORT jstring JNICALL Java_dev_nxnative_android_s2_Native_configureGeneric(
        JNIEnv *env, jclass cls, jstring path, jstring id, jstring modules, jstring build) {
    const char *file = (*env)->GetStringUTFChars(env, path, NULL);
    if (!file) return NULL;
    const char *title = (*env)->GetStringUTFChars(env, id, NULL);
    const char *list = title ? (*env)->GetStringUTFChars(env, modules, NULL) : NULL;
    const char *stamp = list ? (*env)->GetStringUTFChars(env, build, NULL) : NULL;
    const char *error = NULL;
    if (stamp) {
        struct generic_profile p;
        error = generic_profile_read(&p, file, title, list, stamp);
        if (!error) {
            if (dm_rt.named) error = "this process runs a named profile";   // 3DECKER-NX: one profile per process
            else if (!dm_generic.nmodules) { memcpy(&dm_generic, &p, sizeof p); dm_rt_take_generic(&dm_generic); }
            else if (memcmp(&p, &dm_generic, sizeof p)) error = "the pack changed during launch";
        }
        (*env)->ReleaseStringUTFChars(env, build, stamp);
    }
    if (list) (*env)->ReleaseStringUTFChars(env, modules, list);
    if (title) (*env)->ReleaseStringUTFChars(env, id, title);
    (*env)->ReleaseStringUTFChars(env, path, file);
    return error ? (*env)->NewStringUTF(env, error) : NULL;
}
#endif
