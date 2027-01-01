// A game's calls on a sound output that is not open, or not any more (Torchlight 2, MLB The Show 26 ended here), one output too many, and a game that never takes its played buffers back.
// dm/tools/tests/test_audio_frozen.py builds it after t_audio_frozen.c, whose stand-ins it uses, with each host's hle_audio.c
static uint32_t many[AOMAX + 1][16]; static gbuf blk[200]; static int16_t pcm[96 * 2];
int main(void) {
    setenv("DM_AUDIO", "0", 1);   // the silent sink
    uint8_t param[8] = {0}; param[4] = 2;
    static uint32_t g[64] = {48000, 2, FMT_PCM16, STATE_STOPPED};   // as the SDK leaves the front of a closed output
    gbuf b; h_au_SetBuf(&b, pcm, sizeof pcm, sizeof pcm);
    for (int round = 0; round < 2; round++) {   // never opened; then opened, started and closed
        assert(h_au_Start(g) != RES_OK); h_au_Stop(g); h_au_Close(g); h_au_SetVol(g, 0.5f);
        assert(h_au_State(g) == STATE_STOPPED && !h_au_BufCount(g) && !h_au_Played(g) && !h_au_Released(g) && !h_au_Append(g, &b) && !h_au_Flush(g) && h_au_GetVol(g) == 1.f);
        assert(h_au_Rate(g) == 48000 && h_au_Ch(g) == 2 && h_au_Fmt(g) == FMT_PCM16);
        if (round) break;
        assert(!h_au_Open4(g, "DeviceOut", param) && !h_au_Start(g) && h_au_State(g) == STATE_STARTED && h_au_Append(g, &b));
        h_au_Close(g);
    }
    void *gs[1] = {g}; int32_t none[64] = {0};   // an OutputStream that is not open
    assert(h_os_Start(none) != RES_OK && h_os_StartN((void *const *)gs, 1) != RES_OK && !h_os_Free(none) && !h_os_Filled(none) && !h_os_Write(none, pcm, 96) && h_os_Format(none) && h_os_State(none) == OS_NONE);
    h_os_Stop(none); h_os_Purge(none); h_os_Close(none); h_os_Gain(none, 1.f, 0);

    for (int i = 0; i < AOMAX; i++) assert(!h_au_Open4(many[i], NULL, param));
    assert(h_au_Open4(many[AOMAX], NULL, param) == AUD_OUT_OF_RESOURCE && h_au_Start(many[AOMAX]) != RES_OK);   // the one too many is refused, and the others play on
    h_au_Close(many[3]); assert(!h_au_Open4(many[AOMAX], NULL, param)); h_au_Close(many[AOMAX]);                 // a place is free again

    void *a = many[0]; int taken = 0; assert(!h_au_Start(a));   // 2 ms blocks, never taken back: refused once 64 lie there, the game goes on
    for (int i = 0; i < 200; i++) { h_au_SetBuf(&blk[i], pcm, sizeof pcm, sizeof pcm); if (h_au_Append(a, &blk[i])) taken++; usleep(3000); }
    assert(taken == RELMAX);
    for (int i = 0; i < 1000 && h_au_BufCount(a); i++) usleep(1000);
    assert(!h_au_BufCount(a)); int got = 0; while (h_au_Released(a)) got++;
    assert(got == RELMAX && h_au_Append(a, &blk[0]));
    for (int i = 0; i < AOMAX; i++) h_au_Close(many[i]);
    puts("t_audio_closed: PASS"); return 0;
}
