package dev.nxnative.android;

import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** DriverAbi on the JVM (dm/tools/tests/test_android_driver_store.py): small libraries made here, and a real driver's when named */
public final class DriverAbiJvmTest {
    static void check(boolean ok, String what) { if (!ok) { System.out.println("FAIL: " + what); System.exit(1); } }

    /** A 64-bit ELF of a .dynsym and its names: undefined (section 0) or defined, global or weak */
    static byte[] elf(String name, int section, int bind) {
        byte[] str = ("\0libc_known\0" + name + "\0").getBytes(StandardCharsets.US_ASCII);
        int symAt = 64, strAt = symAt + 72, shAt = strAt + str.length;
        ByteBuffer b = ByteBuffer.allocate(shAt + 3 * 64).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(0, 0x464c457f).put(4, (byte) 2).put(5, (byte) 1).putLong(40, shAt).putShort(58, (short) 64).putShort(60, (short) 3);
        b.putInt(symAt + 24, 1).put(symAt + 28, (byte) 0x12);
        b.putInt(symAt + 48, 12).put(symAt + 52, (byte) (bind << 4 | 2)).putShort(symAt + 54, (short) section);
        for (int i = 0; i < str.length; i++) b.put(strAt + i, str[i]);
        b.putInt(shAt + 64 + 4, 11).putLong(shAt + 64 + 24, symAt).putLong(shAt + 64 + 32, 72).putInt(shAt + 64 + 40, 2);
        b.putInt(shAt + 128 + 4, 3).putLong(shAt + 128 + 24, strAt).putLong(shAt + 128 + 32, str.length);
        return b.array();
    }

    static boolean needs(File dir, String file, byte[] body) throws Exception {
        File f = new File(dir, file);
        Files.write(f.toPath(), body);
        return DriverAbi.needsAndroid11(f);
    }

    public static void main(String[] a) throws Exception {
        File d = new File(a[0]);
        check(needs(d, "a.so", elf("mtx_lock", 0, 1)), "an import from Android 11's C library");
        check(!needs(d, "b.so", elf("pthread_mutex_lock", 0, 1)), "an old import");
        check(!needs(d, "c.so", elf("mtx_lock", 7, 1)), "its own mtx_lock");
        check(!needs(d, "d.so", elf("mtx_lock", 0, 2)), "a weak import");
        byte[] cut = java.util.Arrays.copyOf(elf("mtx_lock", 0, 1), 150);
        check(!needs(d, "e.so", cut) && !needs(d, "f.so", new byte[0]) && !needs(d, "g.so", "text".getBytes(StandardCharsets.US_ASCII)) && !DriverAbi.needsAndroid11(new File(d, "none.so")), "damaged, empty or missing: nothing said");
        if (a.length > 1) System.out.println(a[1] + ": " + DriverAbi.needsAndroid11(new File(a[1])));
        System.out.println("ok");
    }
}
