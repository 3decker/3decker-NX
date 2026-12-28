// The last command buffer calls of a thread, in a crash report (../../gfx/nvn/nvn_cmdlast.h)
#include <string.h>
#include "../../gfx/nvn/nvn_cmdlast.h"
static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static void name(uint64_t a, char *b, size_t n) { snprintf(b, n, "main+%#llx", (unsigned long long)a); }
int main(void) {
    static nvn_cmdlast l; char t[2048]; memset(t, '#', sizeof t);
    uint32_t at = 0; CHECK(!nvn_cmdlast_text(&l, &at, name, t, sizeof t) && !t[0], "a thread without calls says \"%s\"", t);
    // SnowRunner's state in its reports: one empty list, then the question whether it records
    nvn_cmdlast_put(&l, CL_ADD_CMD, 0x5000, 0x10000, 0x10); nvn_cmdlast_put(&l, CL_BEGIN, 0x5000, 0, 0x20); nvn_cmdlast_put(&l, CL_END_EMPTY, 0x5000, 8, 0x30);
    nvn_cmdlast_put(&l, CL_IS_REC, 0x5000, 0, 0x40); nvn_cmdlast_put(&l, CL_IS_REC, 0x5000, 0, 0x40);
    CHECK(nvn_cmdlast_text(&l, &at, name, t, sizeof t) && at == 4, "the first line");
    CHECK(!strcmp(t, "AddCommandMemory 0x5000 = 0x10000 at main+0x10; BeginRecording 0x5000 = 0 at main+0x20; EndRecording (empty) 0x5000 = 0x8 at main+0x30; IsRecording 0x5000 = 0 at main+0x40 x2"), "\"%s\"", t);
    nvn_cmdlast_put(&l, CL_IS_REC, 0x5000, 1, 0x40); CHECK(l.n == 5, "another answer is another entry");
    CHECK(nvn_cmdlast_text(&l, &at, name, t, sizeof t) && !strcmp(t, "IsRecording 0x5000 = 0x1 at main+0x40") && !nvn_cmdlast_text(&l, &at, name, t, sizeof t), "the second line: \"%s\"", t);
    for (uint32_t i = 0; i < 40; i++) nvn_cmdlast_put(&l, CL_ASK_CTL, 0x6000 + i, i, 0);   // only the newest are kept, the host's own calls name no place
    int rows = 0; at = 0; while (nvn_cmdlast_text(&l, &at, name, t, sizeof t)) { rows++; if (rows == 1) CHECK(!strncmp(t, "host asks for control memory 0x6018 = 0x18; ", 44) && !strstr(t, "IsRecording") && !strstr(t, " at "), "\"%s\"", t); CHECK(strlen(t) < 480, "a line of %zu characters", strlen(t)); }
    CHECK(rows == NVN_CMDLAST_N / NVN_CMDLAST_ROW && at == l.n, "%d lines", rows);
    for (size_t room = 0; room < 200; room++) { memset(t, '#', sizeof t); at = 0; nvn_cmdlast_text(&l, &at, name, t, room); CHECK(t[room] == '#' && (!room || strlen(t) < room), "past a buffer of %zu", room); }
    if (!fails) printf("t_nvn_cmdlast: ok\n");
    return fails != 0;
}
