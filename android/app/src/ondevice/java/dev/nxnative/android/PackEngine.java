package dev.nxnative.android;

import android.content.Context;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardOpenOption;
import java.util.Map;

/**
 * What runs a step's tool: the native engine (PackNative, libnxpack.so: the embedded CPython running the repository's tools, which load the translator and SPIRV-Tools from the APK through ctypes)
 * or FakeEngine (-PnxPackEngine=fake). The service calls run() on its worker thread, one tool at a time, and interrupt() from any thread.
 */
interface PackEngine {
    /** PackNative.packRun's contract (see there) */
    int run(String tool, String[] argv, String logPath);

    /** PackNative.packInterrupt's contract (see there) */
    void interrupt();

    /** A simulated engine: its pack is a placeholder that is never played */
    boolean simulated();

    /** Exit code of a tool stopped by interrupt() (128 + SIGINT, as a shell reports it) */
    int INTERRUPTED = 130;

    /** The variables set for the tools, in the process too (native code's getenv) */
    ToolEnv TOOL_ENV = new ToolEnv(new ToolEnv.Access() {
        public String get(String key) { return Os.getenv(key); }
        public void set(String key, String value) {
            try { Os.setenv(key, value, true); } catch (ErrnoException e) { throw new IllegalStateException(e); }
        }
        public void unset(String key) {
            try { Os.unsetenv(key); } catch (ErrnoException e) { throw new IllegalStateException(e); }
        }
    });

    /** The tools' environment as the service set it: the native engine passes it with each run (Python reads the process environment only once, at its start) */
    Map<String, String> ENV = TOOL_ENV.vars;

    static PackEngine create(Context c) {
        if ("fake".equals(BuildConfig.NX_PACK_ENGINE)) return new FakeEngine();
        PackNative.context(c);
        return new PackEngine() {
            public int run(String tool, String[] argv, String logPath) { return PackNative.packRun(tool, argv, logPath); }
            public void interrupt() { PackNative.packInterrupt(); }
            public boolean simulated() { return false; }
            // Python starts first: the copy of the environment it takes at its start stays for every run, so no tool's variable may be in it (dm_pack.c RUNNER)
            public void clearenv() { PackNative.startEarly(); PackEngine.super.clearenv(); }
        };
    }

    /** Environment the tools read, set before a run: in ENV (the native engine's runs) and in the process (Os.setenv: native code's getenv) */
    static void setenv(String key, String value) { TOOL_ENV.set(key, value); }

    /** Before the first setenv for a tool: what was set for the tools before it goes, so a job never gets another job's settings (ToolEnv) */
    default void clearenv() { TOOL_ENV.clear(); }
}

/**
 * The Java ↔ native seam (libnxpack.so with libpython3.14.so, loaded in the :pack process only, never with libnxhost.so; android/ondevice/dm_pack.h). Contract:
 * <ul>
 * <li>{@code packRun(tool, argv, logPath)} runs one tool to its end on the calling thread and returns its exit code. {@code tool} is a repository path
 *     ({@code scripts/pack_android.py}, {@code dm/gfx/tools/shader_split.py}, ...) resolved against the tools unpacked from the APK; a Python tool runs in the
 *     embedded CPython by {@code runpy.run_path(tool)} with {@code sys.argv = [tool] + argv}, {@code SystemExit}'s code is the exit code, an uncaught exception
 *     is 1 (its traceback in the log). Its {@code sys.stdout} and {@code sys.stderr} are appended to {@code logPath}, which the caller creates. The environment
 *     is {@link PackEngine#ENV} for that run. The tool reports progress as lines {@code progress <done> <total> <stage>} (or shader_split.py's
 *     {@code progress: <done>/<total>}); the service reads them from the log as it grows. One call at a time per process.</li>
 * <li>The first run in the process unpacks the APK's {@code assets/pack/python.zip} and {@code tools.zip} to {@code filesDir/pack/<version>1/} (python/, repo/ without the games' big tables, ToolsUnpack;
 *     {@code version.txt} names the version, a new APK's zips go to a new folder by rename, the old ones are deleted first), then starts Python with that home.
 *     A failure there is written to the log and the run returns 1.</li>
 * <li>{@code packInterrupt()} asks the running tool to stop: a {@code KeyboardInterrupt} raised in its thread at its next bytecode
 *     ({@code PyThreadState_SetAsyncExc}; {@code PyErr_SetInterrupt} would act only on Python's main thread with Python's SIGINT handler, and the packer has
 *     neither). {@code packRun} then returns {@link PackEngine#INTERRUPTED}. Any thread (it hands the call to a thread of its own, since taking the GIL can wait
 *     for a long C call); nothing when no tool runs. A tool that does not return within 20 s is ended with its process by the service: every step is
 *     restartable.</li>
 * </ul>
 */
final class PackNative {
    private static final String TAG = "nxpack";
    private static Context app;
    private static File root;          // filesDir/pack/<version>, once unpacked and Python started
    private static volatile boolean loaded;

    private PackNative() {}

    static synchronized void context(Context c) { if (app == null) app = c.getApplicationContext(); }

    static native int init0(String pythonHome);

    static native int run0(String tool, String[] args, String[] env, String logPath);

    static native int interrupt0();

    static int packRun(String tool, String[] argv, String logPath) {
        File r;
        try {
            r = start();
            String title;
            synchronized (PackEngine.ENV) { title = PackEngine.ENV.get("DM_GAME"); }
            if (title != null && !title.isEmpty()) game(title);   // 3DECKER-NX: the tools read its tables
        } catch (IOException | RuntimeException | UnsatisfiedLinkError e) {
            Log.e(TAG, "the packer did not start", e);
            log(logPath, "[RED] the packer did not start: " + e + "\n");
            return 1;
        }
        String[] env;
        synchronized (PackEngine.ENV) {
            env = PackEngine.ENV.entrySet().stream().map(x -> x.getKey() + "=" + x.getValue()).toArray(String[]::new);
        }
        return run0(new File(new File(r, "repo"), tool).getPath(), argv, env, logPath);
    }

    /** Starts the packer when it has not started in this process; a failure is left to the run, which says it in its log */
    static void startEarly() {
        try { start(); } catch (IOException | RuntimeException | UnsatisfiedLinkError e) { Log.w(TAG, "the packer did not start: " + e); }
    }

    /** The repository's tools as unpacked from the APK (starts the packer when it has not started in this process) */
    static File repo() throws IOException { return new File(start(), "repo"); }

    private static final String LAYOUT = "1";

    private static InputStream toolsZip() throws IOException { return app.getAssets().open("pack/tools.zip"); }

    /** 3DECKER-NX: the game's profile folder there, dm/games/&lt;title ID&gt;, with its tables, which are unpacked at the first call. Who reads a game's folder takes it from here */
    static synchronized File game(String titleId) throws IOException {
        File dir = start(), mark = new File(dir, "tables/" + titleId);
        boolean there = mark.isFile();
        long t0 = System.nanoTime();
        File game = ToolsUnpack.game(dir, titleId, PackNative::toolsZip);
        if (!there) Log.i(TAG, "unpacked the tables of " + titleId + " in " + (System.nanoTime() - t0) / 1_000_000 + " ms");
        return game;
    }

    static void packInterrupt() {
        if (!loaded) return;
        Thread t = new Thread(() -> Log.i(TAG, "interrupt: " + (interrupt0() > 0 ? "sent" : "no tool running")), "nxpack-interrupt");
        t.setDaemon(true);
        t.start();
    }

    /** Unpacks the Python home and the tools when this APK's are not there yet, loads the library and starts Python (once per process) */
    private static synchronized File start() throws IOException {
        if (root != null) return root;
        if (app == null) throw new IllegalStateException("PackNative.context not set");
        String version;
        try (BufferedReader b = new BufferedReader(new InputStreamReader(app.getAssets().open("pack/version.txt"), StandardCharsets.UTF_8))) {
            version = b.readLine().trim();
        }
        if (!version.matches("[0-9a-f]{16}")) throw new IOException("assets/pack/version.txt: " + version);
        // 3DECKER-NX: the games' big tables come later, each game's with its first tool (ToolsUnpack, game()). LAYOUT is part of the folder's name (hex: PrepareText.REPO_COPY),
        // so an app that expects every game's tables there never finds this folder, nor this one a folder of such an app
        File base = new File(app.getFilesDir(), "pack");
        boolean there = new File(base, version + LAYOUT).isDirectory();
        long t0 = System.nanoTime();
        File dir = ToolsUnpack.tools(base, version + LAYOUT, () -> app.getAssets().open("pack/python.zip"), PackNative::toolsZip);
        if (!there) Log.i(TAG, "unpacked the packer " + version + " in " + (System.nanoTime() - t0) / 1_000_000 + " ms");
        if (!loaded) {
            System.loadLibrary("nxpack");   // its dependency libpython3.14.so comes from the APK too
            loaded = true;
        }
        int rc = init0(new File(dir, "python").getPath());
        if (rc != 0) throw new IOException("Python did not start (home " + new File(dir, "python") + ", dm_pack_init " + rc + "; logcat has its reason)");
        root = dir;
        return root;
    }

    private static void log(String path, String text) {
        try {
            Files.write(new File(path).toPath(), text.getBytes(StandardCharsets.UTF_8), StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (IOException e) {
            Log.w(TAG, "log " + path + ": " + e);
        }
    }
}
