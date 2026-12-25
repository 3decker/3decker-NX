package dev.nxnative.android;

import java.io.EOFException;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 3DECKER-NX: whether a custom GPU driver's library can load on Android 10. Builds made for a newer Android import C functions the C library has from Android 11 (API 30)
 * on: Mesa's threads as C11's mtx_*, cnd_* and thrd_*. Android 10's linker then refuses the library, libadrenotools goes on with the phone's own driver, and an old one
 * draws nothing. The Turnip the Legacy APK carries (27.0.0-R2) is such a build although its meta.json says "minApi": 28, so the library itself is read. No Android
 * classes (JVM test).
 */
final class DriverAbi {
    private DriverAbi() {}

    static final String TEXT = "This driver needs Android 11 or later. On this phone it cannot load, and the phone's own driver is used instead.";

    /** libc.so's functions that the NDK lists from API 30 on and a driver may import (its API 30 library less its API 29 one) */
    private static final Set<String> FROM_30 = new HashSet<>(Arrays.asList("call_once", "cnd_broadcast", "cnd_destroy", "cnd_init", "cnd_signal", "cnd_timedwait", "cnd_wait",
            "mtx_destroy", "mtx_init", "mtx_lock", "mtx_timedlock", "mtx_trylock", "mtx_unlock", "thrd_create", "thrd_current", "thrd_detach", "thrd_equal", "thrd_exit", "thrd_join",
            "thrd_sleep", "thrd_yield", "tss_create", "tss_delete", "tss_get", "tss_set", "memfd_create", "mlock2", "pthread_cond_clockwait", "pthread_mutex_clocklock",
            "pthread_rwlock_clockrdlock", "pthread_rwlock_clockwrlock", "renameat2", "sem_clockwait", "statx"));

    private static final Map<String, Boolean> KNOWN = new ConcurrentHashMap<>();   // a file's answer, by path, size and date

    /** False for a file that cannot be read as an arm64 library: nothing is known, nothing is said */
    static boolean needsAndroid11(File so) {
        String key = so.getPath() + " " + so.length() + " " + so.lastModified();
        Boolean b = KNOWN.get(key);
        if (b == null) {
            try { b = importsAny(so, FROM_30); } catch (IOException | RuntimeException e) { b = false; }
            KNOWN.put(key, b);
        }
        return b;
    }

    /** Whether the library needs one of the names (an undefined symbol that is not weak in its .dynsym) */
    static boolean importsAny(File so, Set<String> names) throws IOException {
        try (RandomAccessFile f = new RandomAccessFile(so, "r")) {
            ByteBuffer h = at(f, 0, 64);
            if (h.getInt(0) != 0x464c457f || h.get(4) != 2 || h.get(5) != 1) throw new IOException("not a 64-bit library");
            long shoff = h.getLong(40);
            int size = h.getShort(58) & 0xffff, count = h.getShort(60) & 0xffff;
            if (size < 64 || count == 0) throw new IOException("no sections");
            ByteBuffer s = at(f, shoff, (long) size * count);
            for (int i = 0; i < count; i++) {
                int o = i * size;
                if (s.getInt(o + 4) != 11) continue;   // SHT_DYNSYM
                int link = s.getInt(o + 40);
                if (link < 0 || link >= count) throw new IOException("no names");
                ByteBuffer sym = at(f, s.getLong(o + 24), s.getLong(o + 32)), str = at(f, s.getLong(link * size + 24), s.getLong(link * size + 32));
                for (int k = 0; k + 24 <= sym.capacity(); k += 24) {
                    if (sym.getShort(k + 6) != 0 || (sym.get(k + 4) & 0xf0) == 0x20) continue;   // defined here, or weak
                    int from = sym.getInt(k), to = from;
                    while (to < str.capacity() && str.get(to) != 0) to++;
                    if (to > from && names.contains(new String(str.array(), from, to - from, StandardCharsets.US_ASCII))) return true;
                }
                return false;
            }
            throw new IOException("no dynamic symbols");
        }
    }

    private static ByteBuffer at(RandomAccessFile f, long from, long size) throws IOException {
        if (from < 0 || size < 0 || size > 16 << 20 || from + size > f.length()) throw new EOFException("cut short");
        byte[] b = new byte[(int) size];
        f.seek(from);
        f.readFully(b);
        return ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
    }
}
