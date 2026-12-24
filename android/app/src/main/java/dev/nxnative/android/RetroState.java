package dev.nxnative.android;

import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.zip.CRC32;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

/**
 * 3DECKER-NX: a save state on disk, for every console on LibretroDroid (RetroPlay): the core's bytes with its picture, its date, and what it belongs to (the core's
 * version, the game's own fingerprint, the battery save there was). One file, written whole or not at all, so a state never shows another one's picture.
 * <ul>
 * <li>Three slots a game: states/&lt;name&gt;.state (the only one of the versions before; their files are the core's bytes alone and still load), .state2 and .state3.</li>
 * <li>The automatic state is apart from them, in resume/, with the game's fingerprint in its name: two games with one file name do not write over each other's.</li>
 * </ul>
 * No Android classes: RetroStateJvmTest runs it.
 */
final class RetroState {
    static final int SLOTS = 3;
    static final long SPARE = 8L << 20;          // free space a write leaves on the phone
    static final long SHORT_MS = 60_000;         // a game played for less does not replace an automatic state the player did not continue from
    private static final byte[] MAGIC = {'3', 'D', 'N', 'X', 'S', 'T', 'A', 'T'};
    private static final int VERSION = 1, MAX_PICTURE = 1 << 20, MAX_STATE = 256 << 20;

    enum Result { OK, NO_SPACE, FAILED }

    /** What a state's file says of it */
    static final class Info {
        String core = "", game = "";   // empty in a file of the versions before
        long time;
        boolean old;                   // a file of the versions before: the core's bytes alone
        boolean broken;                // cut short or not readable
        boolean save;                  // there was a battery save, and its CRC-32
        int saveCrc;
        byte[] picture = {};           // a JPEG, or empty
        private int size, crc, packed;
        private long at;               // where the packed bytes begin
    }

    private RetroState() {}

    /** A slot's file, 1 to SLOTS */
    static File slot(File states, String name, int n) { return new File(states, name + ".state" + (n == 1 ? "" : String.valueOf(n))); }

    static File auto(File dir, String name, String game) { return new File(new File(dir, "resume"), name + "." + game + ".state"); }

    /** A game's fingerprint: its bytes' CRC-32 (a disc's or a large file's: the first bytes with the size) */
    static String game(byte[] bytes, long size) {
        CRC32 c = new CRC32();
        c.update(bytes);
        for (int i = 0; i < 64; i += 8) c.update((int) (size >>> i) & 0xFF);
        return String.format("%08x", c.getValue());
    }

    static int crc(byte[] b) {
        CRC32 c = new CRC32();
        c.update(b);
        return (int) c.getValue();
    }

    /** The core gave a state. LibretroDroid does not say when a core refuses: its memory is then as it was made, empty */
    static boolean usable(byte[] state) {
        if (state != null) for (byte b : state) if (b != 0) return true;
        return false;
    }

    /** The state in f, over what f held only once it is all on disk. free: the phone's free bytes */
    static Result write(File f, Info i, byte[] state, long free) {
        if (!usable(state)) return Result.FAILED;
        byte[] all;
        try {
            ByteArrayOutputStream b = new ByteArrayOutputStream(1 << 16);
            DataOutputStream o = new DataOutputStream(b);
            byte[] picture = i.picture == null || i.picture.length > MAX_PICTURE ? new byte[0] : i.picture, packed = pack(state);
            o.write(MAGIC);
            o.writeInt(VERSION);
            o.writeUTF(i.core);
            o.writeUTF(i.game);
            o.writeLong(i.time);
            o.writeBoolean(i.save);
            o.writeInt(i.saveCrc);
            o.writeInt(state.length);
            o.writeInt(crc(state));
            o.writeInt(packed.length);
            o.writeInt(picture.length);
            o.write(picture);
            o.write(packed);
            all = b.toByteArray();
        } catch (IOException | OutOfMemoryError e) {
            return Result.FAILED;
        }
        if (free < all.length + SPARE) return Result.NO_SPACE;
        File dir = f.getParentFile();
        if (dir != null && !dir.isDirectory() && !dir.mkdirs()) return Result.FAILED;
        return RetroSave.writeAtomic(f, all) ? Result.OK : Result.FAILED;
    }

    private static byte[] pack(byte[] state) {
        Deflater d = new Deflater(Deflater.BEST_SPEED);
        try {
            d.setInput(state);
            d.finish();
            ByteArrayOutputStream o = new ByteArrayOutputStream(Math.max(1 << 12, state.length / 4));
            byte[] b = new byte[1 << 16];
            while (!d.finished()) o.write(b, 0, d.deflate(b));
            return o.toByteArray();
        } finally {
            d.end();
        }
    }

    /** What f says of itself, without its state; null when there is no state */
    static Info info(File f) {
        long length = f.length();
        if (!f.isFile() || length == 0) return null;
        Info i = new Info();
        i.time = f.lastModified();
        try (DataInputStream in = new DataInputStream(new BufferedInputStream(new FileInputStream(f)))) {
            read(in, i, length);
        } catch (IOException | RuntimeException e) {
            i.broken = !i.old;
        }
        return i;
    }

    private static void read(DataInputStream in, Info i, long length) throws IOException {
        byte[] m = new byte[MAGIC.length];
        if (length < MAGIC.length) { i.old = true; return; }
        in.readFully(m);
        if (!Arrays.equals(m, MAGIC)) { i.old = true; return; }
        if (in.readInt() != VERSION) throw new IOException("another version's file");
        i.core = in.readUTF();
        i.game = in.readUTF();
        i.time = in.readLong();
        i.save = in.readBoolean();
        i.saveCrc = in.readInt();
        i.size = in.readInt();
        i.crc = in.readInt();
        i.packed = in.readInt();
        int picture = in.readInt();
        long head = MAGIC.length + 4 + utf(i.core) + utf(i.game) + 8 + 1 + 4 + 4 + 4 + 4 + 4;
        if (picture < 0 || picture > MAX_PICTURE || i.size <= 0 || i.size > MAX_STATE || i.packed <= 0 || head + picture + i.packed != length) throw new IOException("cut short");
        i.picture = new byte[picture];
        in.readFully(i.picture);
        i.at = head + picture;
    }

    private static int utf(String s) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        new DataOutputStream(b).writeUTF(s);
        return b.size();
    }

    /** The core's bytes in f; null when there are none or they are not what was written */
    static byte[] state(File f) {
        try {
            byte[] all = Files.readAllBytes(f.toPath());
            if (all.length == 0) return null;
            Info i = new Info();
            read(new DataInputStream(new ByteArrayInputStream(all)), i, all.length);
            if (i.old) return all;
            byte[] out = new byte[i.size];
            Inflater d = new Inflater();
            try {
                d.setInput(all, (int) i.at, i.packed);
                int n = 0;
                while (n < out.length) {
                    int got = d.inflate(out, n, out.length - n);
                    if (got == 0) return null;
                    n += got;
                }
            } finally {
                d.end();
            }
            return crc(out) == i.crc ? out : null;
        } catch (IOException | DataFormatException | RuntimeException | OutOfMemoryError e) {
            return null;
        }
    }

    /** Made by another version of the core; a file of the versions before does not say */
    static boolean otherCore(Info i, String core) { return !i.old && !i.core.equals(core); }

    /** Of another game whose file has the same name */
    static boolean otherGame(Info i, String game) { return !i.old && !i.game.equals(game); }

    /** Whether the automatic state is offered at the start: only one that is whole, of this very game and made by this core */
    static boolean offer(Info i, String core, String game) { return i != null && !i.old && !i.broken && !otherCore(i, core) && !otherGame(i, game); }

    /** Whether the battery save on disk is not the one there was with the state */
    static boolean saveChanged(Info i, byte[] save) {
        boolean now = save != null && save.length > 0;
        return now != i.save || now && crc(save) != i.saveCrc;
    }

    /** Leaving soon after not continuing: the automatic state there is stays, a tap by mistake does not lose it */
    static boolean keepOld(boolean declined, long playedMs) { return declined && playedMs < SHORT_MS; }

    /** The picture without the black around it: {left, top, right, bottom}; all of it when it is black or next to nothing would be left. px: ARGB, row by row */
    static int[] trim(int[] px, int w, int h) {
        int l = w, t = h, r = 0, b = 0;
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
            int p = px[y * w + x];
            if ((p >> 16 & 0xFF) < 12 && (p >> 8 & 0xFF) < 12 && (p & 0xFF) < 12) continue;
            l = Math.min(l, x); r = Math.max(r, x + 1);
            t = Math.min(t, y); b = Math.max(b, y + 1);
        }
        return r - l < w / 8 || b - t < h / 8 ? new int[] {0, 0, w, h} : new int[] {l, t, r, b};
    }
}
