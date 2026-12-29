/* 3DECKER-NX: in place of Beetle PCE Fast's audioreader.c, which plays a CD's Ogg Vorbis tracks with Tremor: this app opens no CD games, so neither is built. No file is one */
#include "audioreader.h"

AudioReader *AR_Open(cdstream *fp) { (void)fp; return 0; }

void AR_Close(AudioReader *r) { (void)r; }

int64_t AR_Read(AudioReader *r, int64_t frame_offset, int16_t *buffer, int64_t frames) { (void)r; (void)frame_offset; (void)buffer; (void)frames; return 0; }

int64_t AR_FrameCount(AudioReader *r) { (void)r; return 0; }
