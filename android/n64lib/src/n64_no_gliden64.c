/* 3DECKER-NX: what mupen64plus-next links against when GLideN64 is left out (android/n64lib/README.md). Copyright (C) 2026 3decker-NX contributors.
 *
 * This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the
 * Free Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed WITHOUT ANY WARRANTY; see
 * the GNU General Public License (LICENSE at the repository root).
 *
 * Written from the interfaces only (mupen64plus-core's plugin.c DEFINE_GFX list, libretro.c's and glsm.c's calls): no GLideN64 code. The core still
 * names GLideN64 as a renderer it can switch to, and falls back to it when paraLLEl-RDP cannot start; here that renderer is one that refuses to
 * start, so such a game stops with an error instead of drawing nothing. The app asks for paraLLEl-RDP and paraLLEl-RSP in its core options. */
#include <stdint.h>
#include <stdlib.h>
#include <android/log.h>

#include "m64p_types.h"
#include "m64p_plugin.h"

#define TDX_TAG "n64"
#define TDX_NOT_HERE() __android_log_print(ANDROID_LOG_ERROR, TDX_TAG, "%s: GLideN64 is not in this build; use paraLLEl-RDP", __func__)

/* GLideN64's N64.cpp defines the RSP memory pointers that cxd4 (rsp-cxd4/su.c) declares extern; cxd4 sets them in its InitiateRSP */
uint8_t *DMEM;
uint8_t *IMEM;

m64p_error gln64PluginGetVersion(m64p_plugin_type *type, int *version, int *api, const char **name, int *caps)
{
    if (type) *type = M64PLUGIN_GFX;
    if (version) *version = 0;
    if (api) *api = 0;
    if (name) *name = "none (GLideN64 not built)";
    if (caps) *caps = 0;
    return M64ERR_SUCCESS;
}

void gln64ChangeWindow(void) { }
int gln64InitiateGFX(GFX_INFO info) { (void)info; TDX_NOT_HERE(); return 0; }
void gln64MoveScreen(int x, int y) { (void)x; (void)y; }
void gln64ProcessDList(void) { }
void gln64ProcessRDPList(void) { }
void gln64RomClosed(void) { }
int gln64RomOpen(void) { TDX_NOT_HERE(); return 0; }
void gln64ShowCFB(void) { }
void gln64UpdateScreen(void) { }
void gln64ViStatusChanged(void) { }
void gln64ViWidthChanged(void) { }
void gln64ReadScreen2(void *dest, int *width, int *height, int front) { (void)dest; (void)front; if (width) *width = 0; if (height) *height = 0; }
void gln64SetRenderingCallback(void (*callback)(int)) { (void)callback; }
void gln64FBRead(unsigned int addr) { (void)addr; }
void gln64FBWrite(unsigned int addr, unsigned int size) { (void)addr; (void)size; }
void gln64FBGetFrameBufferInfo(void *p) { (void)p; }

/* libretro.c, on a GL context reset with GLideN64 selected */
void gln64DestroyGfxContext(void) { }
void gln64ReinitGfxContext(void) { }

/* libretro.c's threaded-GLideN64 coroutine entry: never started without GLideN64; a libco entry must not return */
void gln64_thr_gl_invoke_command_loop(void) { TDX_NOT_HERE(); abort(); }

/* glsm.c (libretro-common) calls these on a GL context reset; they are GLideN64's */
void initGLFunctions(void) { }
void retroChangeWindow(void) { }
void threaded_gl_safe_shutdown(void) { }
