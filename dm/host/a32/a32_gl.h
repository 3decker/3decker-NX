/* 3DECKER-NX: EGL and OpenGL for 32-bit games. The host's side is the 64-bit games' own (dm/gfx/vk_android/vka_gl.c, vka_glwin.inc: the phone's OpenGL ES driver);
   here are the kinds the 32-bit bridge places each function's arguments by (a32_gl_sigs.h, dm/tools/a32_glsigs.py), and the few functions whose memory a 32-bit
   game cannot use as it is. Rune Factory 4 Special draws with NVN but makes an EGL context at its start, and stopped when eglGetDisplay answered 0 (report #7590).
   nxnative's own 32-bit side (dm/host/hle_arm32.c, seedds, MIT) gives this game 14 EGL and 83 OpenGL names; all of them are here. */
#pragma once
#include <stddef.h>

typedef struct { const char *name, *ret, *params; } a32_glsig;   /* kinds: dm/tools/a32/hostsigs.py */
/* the kinds of an EGL / OpenGL function; NULL: not one of them, or one a 32-bit game cannot be given (glMapBufferRange, ...) */
const a32_glsig *a32_gl_sig(const char *name);
/* the function the bridge calls for name: real (the 64-bit side's), or the one here that stands before it */
void *a32_gl_fn(const char *name, void *real);
/* low: size bytes below 4 GB, never given back (the strings of glGetString); NULL without room */
void a32_gl_init(void *(*low)(size_t size));
/* an empty string the game can read (any 0 byte of its modules), for a text that finds no room */
void a32_gl_empty(const char *s);
