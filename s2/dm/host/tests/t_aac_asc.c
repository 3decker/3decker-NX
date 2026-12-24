// aac_asc.h: how many samples an AAC packet gives: SBR named (object type 5 or 29), implicit (the track's rate twice the core's) or possible (24 kHz or less)
#include <stdio.h>
#include "../aac_asc.h"
static int fails;
#define CHECK(c, what) do { if (!(c)) { fails++; printf("FAIL line %d: %s\n", __LINE__, what); } } while (0)
int main(void) {
    const uint8_t lc24[2] = {0x13, 0x10}, lc48[2] = {0x11, 0x90}, lc44[2] = {0x12, 0x10}, he[2] = {0x2b, 0x10}, ps[2] = {0xeb, 0x10};
    CHECK(aac_packet_samples(48000, lc24, 2) == 2048, "implicit SBR: a 48 kHz track of a 24 kHz core");
    CHECK(aac_packet_samples(48000, lc48, 2) == 1024, "plain AAC-LC, 48 kHz");
    CHECK(aac_packet_samples(44100, lc44, 2) == 1024, "plain AAC-LC, 44.1 kHz");
    CHECK(aac_packet_samples(44100, he, 2) == 2048 && aac_packet_samples(48000, ps, 2) == 2048, "SBR named by the object type");
    CHECK(aac_packet_samples(24000, lc24, 2) == 2048, "24 kHz in the track: SBR can be in the packets (Pikmin 3 Deluxe)");
    CHECK(aac_packet_samples(48000, 0, 0) == 1024 && aac_packet_samples(0, lc24, 2) == 1024 && aac_packet_samples(48000, lc24, 1) == 1024, "no or short configuration, no rate");
    printf(fails ? "t_aac_asc: %d FAILED\n" : "t_aac_asc: OK\n", fails); return fails != 0;
}
