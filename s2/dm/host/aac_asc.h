// AAC with SBR (HE-AAC): how many samples a packet gives, from the track's rate and its AudioSpecificConfig. An AAC-LC packet gives 1,024 a channel; with SBR 2,048, at twice the core's
// rate. The configuration may name SBR (object type 5 or 29) or not (object type 2 with the core's rate, the SBR data only in the packets); then the track's rate tells: twice the core's
// is the SBR rate. A track that gives the core's own rate, 24 kHz or less, counts as SBR too: AMediaCodec finds the data in the packets by itself (Pikmin 3 Deluxe's opening movie).
// GetOutputBufferSize's answer and md_aac's limit (hle_movie.c) both come from here, so the decoder never gives more than is taken.
// From Swap2-Native d9df7fb (pull request #43, MIT), after Banana Native eb08d240; the 24 kHz rule is ours. The same file in dm/host and s2/dm/host
#pragma once
#include <stdint.h>

static inline int aac_sbr(int rate, const uint8_t *asc, int n) {   // 1: a packet can give 2,048 samples a channel
    static const int rates[13] = {96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350};
    if (rate > 0 && rate <= 24000) return 1;
    if (!asc || n < 1) return 0;
    int type = asc[0] >> 3; if (type == 5 || type == 29) return 1;
    if (type != 2 || n < 2) return 0;
    int fi = (asc[0] & 7) << 1 | asc[1] >> 7;
    return fi < 13 && rate == 2 * rates[fi];
}
static inline int aac_packet_samples(int rate, const uint8_t *asc, int n) { return aac_sbr(rate, asc, n) ? 2048 : 1024; }
