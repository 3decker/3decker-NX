// dm/host/sdk_word.h on a made-up code buffer: the word changes only for its game, its sdk build and the word it expects
#include "../sdk_word.h"
#include <stdio.h>
#include <stdlib.h>
#define CHECK(c, what) do { if (!(c)) { printf("FAIL %s\n", what); return 1; } } while (0)
enum { N = 0x82000, OFF = 0x81d14 };
int main(void) {
    const char *B = "9f834fc45b7849a9472b28f7167698f1";
    uint8_t *t = calloc(1, N), *was = calloc(1, N); uint32_t udf = 0xe7ffdefe, v;
    memcpy(t + OFF, &udf, 4); memcpy(was, t, N);
    CHECK(sdk_word_apply(0x010079400BEE0000, B, t, N) == 0 && !memcmp(t, was, N), "another game with this sdk build is left alone");
    CHECK(sdk_word_apply(0x0100DE70085E8000, "9de92bad67c4150268943ab4843ace65", t, N) == 0 && !memcmp(t, was, N), "another sdk build is left alone");
    CHECK(sdk_word_apply(0x0100DE70085E8000, "", t, N) == 0 && !memcmp(t, was, N), "an sdk without a build ID is left alone");
    CHECK(sdk_word_apply(0x0100DE70085E8000, B, t, OFF) == -1 && !memcmp(t, was, N), "a word outside the code is refused");
    uint32_t nop = 0xd503201f; memcpy(t + OFF, &nop, 4); memcpy(was, t, N);
    CHECK(sdk_word_apply(0x0100DE70085E8000, B, t, N) == -1 && !memcmp(t, was, N), "another word there is refused");
    for (int k = 0; k < 2; k++) {
        memcpy(t + OFF, &udf, 4); memcpy(was, t, N);
        CHECK(sdk_word_apply(k ? 0x0100DE70085E8000 : 0x01008D4007A1E000, B, t, N) == 1, "changed");
        memcpy(&v, t + OFF, 4); CHECK(v == 0xd65f03c0, "a ret"); memcpy(t + OFF, &udf, 4); CHECK(!memcmp(t, was, N), "nothing else changed");
    }
    puts("ok"); return 0;
}
