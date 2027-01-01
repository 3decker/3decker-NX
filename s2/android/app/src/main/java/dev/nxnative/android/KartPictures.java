package dev.nxnative.android;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES30;
import android.util.Log;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;

/**
 * The pictures of the race map page (KartCompanionView): each is read from the player's own game file once (Native.kartPicture) and kept, decoded, in this app's cache folder. The GPU
 * decodes them, in a GL context of its own on the page's picture thread, before a race rather than in it; the game's own Vulkan is not involved.
 * From Alpine 2.0.840's AstcDecoder.cut (GPL-3.0-or-later; s2/android/NOTICE.md).
 */
final class KartPictures {
    private static final String TAG = "nxnative";
    private static final int MOST = 1024, HEAD = 24, MAGIC = 0x5049434b;   // the largest width kept; dm/host/android/mkw_pic.h KART_PIC

    private KartPictures() {}

    // GL_COMPRESSED_RGBA_ASTC_*_KHR (non-SRGB so sampling into GL_RGBA8 FBO keeps sRGB 1:1)
    private static int glAstcFormat(int bw, int bh) {
        if (bw == 4  && bh == 4)  return 0x93B0;
        if (bw == 5  && bh == 4)  return 0x93B1;
        if (bw == 5  && bh == 5)  return 0x93B2;
        if (bw == 6  && bh == 5)  return 0x93B3;
        if (bw == 6  && bh == 6)  return 0x93B4;
        if (bw == 8  && bh == 5)  return 0x93B5;
        if (bw == 8  && bh == 6)  return 0x93B6;
        if (bw == 8  && bh == 8)  return 0x93B7;
        if (bw == 10 && bh == 5)  return 0x93B8;
        if (bw == 10 && bh == 6)  return 0x93B9;
        if (bw == 10 && bh == 8)  return 0x93BA;
        if (bw == 10 && bh == 10) return 0x93BB;
        if (bw == 12 && bh == 10) return 0x93BC;
        if (bw == 12 && bh == 12) return 0x93BD;
        return 0;
    }

    /** One picture with its transparency and colours as they are; null when it cannot be had */
    static synchronized Bitmap cut(Context ctx, String rel) {
        boolean ocarina = rel.startsWith("UI/");   // OcarinaMapView's
        File dir = new File(ctx.getCacheDir(), ocarina ? "ocarina_map" : "race_map");
        if (!dir.isDirectory() && !dir.mkdirs()) return null;
        String safe = rel.replaceAll("[^A-Za-z0-9_-]", "_");
        File png = new File(dir, safe + ".png"), raw = new File(dir, safe + ".raw"), tmp = new File(dir, safe + ".tmp");
        if (png.isFile()) { Bitmap b = BitmapFactory.decodeFile(png.getPath()); if (b != null) return b; png.delete(); }
        try {
            int rc = ocarina ? Native.ootPicture(rel, raw.getPath()) : Native.kartPicture(rel, raw.getPath());
            if (ocarina && rc == -2) return null;   // not one of the game's files: the next name is tried
            if (rc != 0) { Log.w(TAG, "race map: " + rel + " not read, " + rc); return null; }
            Bitmap b = decode(Files.readAllBytes(raw.toPath()));
            if (b == null) { Log.w(TAG, "race map: " + rel + " not decoded"); return null; }
            boolean kept;
            try (FileOutputStream o = new FileOutputStream(tmp)) { kept = b.compress(Bitmap.CompressFormat.PNG, 100, o); }
            if (!kept || !tmp.renameTo(png)) tmp.delete();
            return b;
        } catch (IOException | RuntimeException | OutOfMemoryError e) { Log.w(TAG, "race map: " + rel + ": " + e); tmp.delete(); return null; }
        finally { raw.delete(); }
    }

    private static Bitmap decode(byte[] all) {
        if (all.length < HEAD) return null;
        ByteBuffer h = ByteBuffer.wrap(all, 0, HEAD).order(ByteOrder.LITTLE_ENDIAN);
        if (h.getInt() != MAGIC) return null;
        int w = h.getInt(), t = h.getInt(), fmt = h.getInt(), bw = h.getInt(), bh = h.getInt(), n = all.length - HEAD;
        if (w < 1 || t < 1 || w > 4096 || t > 4096 || bw < 1 || bh < 1) return null;
        if (fmt >>> 8 == 0x0b) {   // plain RGBA
            if (n < w * t * 4) return null;
            for (int i = HEAD; i < HEAD + w * t * 4; i += 4) { int a = all[i + 3] & 255; for (int k = 0; k < 3; k++) all[i + k] = (byte) ((all[i + k] & 255) * a / 255); }   // (a bitmap holds its colours times their alpha)
            Bitmap b = Bitmap.createBitmap(w, t, Bitmap.Config.ARGB_8888);
            b.copyPixelsFromBuffer(ByteBuffer.wrap(all, HEAD, w * t * 4).slice());
            return b;
        }
        int gl = glAstcFormat(bw, bh), size = (w + bw - 1) / bw * ((t + bh - 1) / bh) * 16;
        if (gl == 0 || n < size) return null;
        int ow = Math.min(w, MOST), oh = Math.max(1, Math.round((float) t * ow / w));
        ByteBuffer d = ByteBuffer.allocateDirect(size).order(ByteOrder.nativeOrder());
        d.put(all, HEAD, size).position(0);
        try (Gles g = new Gles()) { return g.ok ? g.draw(d, size, gl, w, t, ow, oh) : null; }
    }

    /** A GL context of its own on this thread, for one picture. eglTerminate ends only this use of the display: Android counts the eglInitialize calls */
    private static final class Gles implements AutoCloseable {
        private final EGLDisplay dpy = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
        private EGLContext ctx = EGL14.EGL_NO_CONTEXT;
        private EGLSurface surf = EGL14.EGL_NO_SURFACE;
        private boolean up;
        final boolean ok;

        Gles() { ok = open(); if (!ok) close(); }

        private boolean open() {
            if (dpy == EGL14.EGL_NO_DISPLAY) return false;
            int[] ver = new int[2];
            if (!EGL14.eglInitialize(dpy, ver, 0, ver, 1)) return false;
            up = true;
            int[] cfgAttribs = {
                EGL14.EGL_RENDERABLE_TYPE, 0x0040, // EGL_OPENGL_ES3_BIT_KHR
                EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT,
                EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8,
                EGL14.EGL_BLUE_SIZE, 8, EGL14.EGL_ALPHA_SIZE, 8,
                EGL14.EGL_NONE
            };
            EGLConfig[] cfgs = new EGLConfig[1];
            int[] nCfg = new int[1];
            if (!EGL14.eglChooseConfig(dpy, cfgAttribs, 0, cfgs, 0, 1, nCfg, 0) || nCfg[0] < 1) return false;
            int[] ctxAttribs = { EGL14.EGL_CONTEXT_CLIENT_VERSION, 3, EGL14.EGL_NONE };
            ctx = EGL14.eglCreateContext(dpy, cfgs[0], EGL14.EGL_NO_CONTEXT, ctxAttribs, 0);
            int[] pbufAttribs = { EGL14.EGL_WIDTH, 1, EGL14.EGL_HEIGHT, 1, EGL14.EGL_NONE };
            surf = EGL14.eglCreatePbufferSurface(dpy, cfgs[0], pbufAttribs, 0);
            return ctx != EGL14.EGL_NO_CONTEXT && surf != EGL14.EGL_NO_SURFACE && EGL14.eglMakeCurrent(dpy, surf, surf, ctx);
        }

        @Override public void close() {
            if (!up) return;
            up = false;
            EGL14.eglMakeCurrent(dpy, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
            if (surf != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(dpy, surf);
            if (ctx != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(dpy, ctx);
            EGL14.eglTerminate(dpy);
        }

        Bitmap draw(ByteBuffer texData, int dataLen, int glFmt, int w, int h, int outW, int outH) {
            int[] tex = new int[2];
            GLES30.glGenTextures(2, tex, 0);
            // Source ASTC texture
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[0]);
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR);
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR);
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE);
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE);
            GLES30.glCompressedTexImage2D(GLES30.GL_TEXTURE_2D, 0, glFmt, w, h, 0, dataLen, texData);
            if (GLES30.glGetError() != GLES30.GL_NO_ERROR) {
                GLES30.glDeleteTextures(2, tex, 0);
                return null;
            }

            // Target RGBA8 texture + FBO
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[1]);
            GLES30.glTexImage2D(GLES30.GL_TEXTURE_2D, 0, GLES30.GL_RGBA8, outW, outH, 0,
                    GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, null);
            int[] fbo = new int[1];
            GLES30.glGenFramebuffers(1, fbo, 0);
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, fbo[0]);
            GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0,
                    GLES30.GL_TEXTURE_2D, tex[1], 0);
            if (GLES30.glCheckFramebufferStatus(GLES30.GL_FRAMEBUFFER) != GLES30.GL_FRAMEBUFFER_COMPLETE) {
                GLES30.glDeleteFramebuffers(1, fbo, 0);
                GLES30.glDeleteTextures(2, tex, 0);
                return null;
            }

            int prog = buildBlitProgram();
            if (prog == 0) {
                GLES30.glDeleteFramebuffers(1, fbo, 0);
                GLES30.glDeleteTextures(2, tex, 0);
                return null;
            }

            GLES30.glViewport(0, 0, outW, outH);
            GLES30.glClearColor(0, 0, 0, 0);
            GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT);
            GLES30.glUseProgram(prog);
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0);
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, tex[0]);
            GLES30.glUniform1i(GLES30.glGetUniformLocation(prog, "uTex"), 0);
            GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, 3);
            GLES30.glFinish();

            ByteBuffer pixels = ByteBuffer.allocateDirect(outW * outH * 4).order(ByteOrder.nativeOrder());
            GLES30.glReadPixels(0, 0, outW, outH, GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, pixels);
            pixels.position(0);

            GLES30.glDeleteProgram(prog);
            GLES30.glDeleteFramebuffers(1, fbo, 0);
            GLES30.glDeleteTextures(2, tex, 0);

            Bitmap bmp = Bitmap.createBitmap(outW, outH, Bitmap.Config.ARGB_8888);
            bmp.copyPixelsFromBuffer(pixels);
            return bmp;
        }
    }

    private static int buildBlitProgram() {
        final String vsSrc =
            "#version 300 es\n" +
            "out vec2 vUv;\n" +
            "void main() {\n" +
            "  vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);\n" +
            "  vUv = p;\n" +
            "  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);\n" +
            "}\n";
        final String fsCut = "#version 300 es\nprecision highp float;\nin vec2 vUv;\nuniform sampler2D uTex;\nout vec4 fragColor;\nvoid main() { vec4 c = texture(uTex, vUv); fragColor = vec4(c.rgb * c.a, c.a); }\n";
        int vs = compileShader(GLES30.GL_VERTEX_SHADER, vsSrc);
        int fs = compileShader(GLES30.GL_FRAGMENT_SHADER, fsCut);
        if (vs == 0 || fs == 0) return 0;
        int prog = GLES30.glCreateProgram();
        GLES30.glAttachShader(prog, vs);
        GLES30.glAttachShader(prog, fs);
        GLES30.glLinkProgram(prog);
        GLES30.glDeleteShader(vs);
        GLES30.glDeleteShader(fs);
        int[] ok = new int[1];
        GLES30.glGetProgramiv(prog, GLES30.GL_LINK_STATUS, ok, 0);
        if (ok[0] == 0) { GLES30.glDeleteProgram(prog); return 0; }
        return prog;
    }

    private static int compileShader(int type, String src) {
        int s = GLES30.glCreateShader(type);
        GLES30.glShaderSource(s, src);
        GLES30.glCompileShader(s);
        int[] ok = new int[1];
        GLES30.glGetShaderiv(s, GLES30.GL_COMPILE_STATUS, ok, 0);
        if (ok[0] == 0) { GLES30.glDeleteShader(s); return 0; }
        return s;
    }
}
