package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

/** 3DECKER-NX: DiscFiles on a PC (dm/tools/tests/test_android_sega_ps1.py) */
public final class DiscFilesJvmTest {
    private static void eq(Object want, Object got) {
        if (!Objects.equals(want, got)) throw new AssertionError("want " + want + ", got " + got);
    }

    private static byte[] with(int size, int at, String word) {
        byte[] b = new byte[size], w = word.getBytes(StandardCharsets.ISO_8859_1);
        System.arraycopy(w, 0, b, at, w.length);
        return b;
    }

    public static void main(String[] a) {
        // which console
        eq("GEN", DiscFiles.segaKind("Game (USA).MD"));
        eq("GEN", DiscFiles.segaKind("game.bin"));
        eq("SMS", DiscFiles.segaKind("game.sms"));
        eq("GG", DiscFiles.segaKind("game.gg"));
        eq("32X", DiscFiles.segaKind("game.32x"));
        eq("SCD", DiscFiles.segaKind("game.cue"));
        eq("SCD", DiscFiles.segaKind("game.m3u"));
        eq(null, DiscFiles.segaKind("game.nes"));
        eq(null, DiscFiles.segaKind(null));
        eq(true, DiscFiles.segaCartridge("game.sms"));
        eq(false, DiscFiles.segaCartridge("game.chd"));

        // a README.md and a disc's track are not cartridges
        byte[] rom = with(0x400, 0x100, "SEGA MEGA DRIVE "), text = with(0x400, 0, "# A readme");
        eq(true, DiscFiles.cartridge("a.md", rom));
        eq(true, DiscFiles.cartridge("a.bin", with(0x400, 0x100, " SEGA GENESIS")));
        eq(false, DiscFiles.cartridge("README.md", text));
        eq(false, DiscFiles.cartridge("track.bin", new byte[0x930]));
        eq(true, DiscFiles.cartridge("a.sms", text));
        eq(false, DiscFiles.cartridge("a.sms", new byte[10]));
        eq(false, DiscFiles.cartridge("a.md", null));
        eq(false, DiscFiles.genesisHeader(rom, 0x20));   // a short read
        byte[] track = with(0x800, 0x100, "SEGA MEGA DRIVE ");   // a Sega CD's data track of 2048-byte sectors: beside its .cue it was a Genesis game too
        System.arraycopy("SEGADISCSYSTEM  ".getBytes(StandardCharsets.ISO_8859_1), 0, track, 0, 16);
        eq(false, DiscFiles.genesisHeader(track, 0x110));
        eq(false, DiscFiles.cartridge("Game (Track 1).bin", track));

        // .cue and .m3u
        eq(Arrays.asList("A (Track 1).bin", "A2.bin"), DiscFiles.cueFiles("FILE \"A (Track 1).bin\" BINARY\r\n  TRACK 01 MODE2/2352\r\n file A2.bin BINARY\nFILE \"A2.bin\" BINARY"));
        eq(Arrays.asList(), DiscFiles.cueFiles("not a cue"));
        eq(Arrays.asList("A (Disc 1).cue", "A (Disc 2).chd"), DiscFiles.playlist("\uFEFFA (Disc 1).cue\r\n#EXTM3U\r\n\r\n A (Disc 2).chd|Second disc \n"));
        eq(false, DiscFiles.sibling("../a.bin"));
        eq(false, DiscFiles.sibling("C:\\a.bin"));
        eq(false, DiscFiles.sibling(".."));
        eq(true, DiscFiles.sibling("a.bin"));

        // one memory card for a game's discs
        eq("Game (USA)", DiscFiles.saveName("Game (USA) (Disc 1).cue"));
        eq("Game (USA)", DiscFiles.saveName("Game (USA) (Disc 2 of 3).chd"));
        eq("Game (USA)", DiscFiles.saveName("Game (USA).m3u"));
        eq("(Disc 1)", DiscFiles.saveName("(Disc 1).cue"));

        // one game on two of Sega's consoles: two saves
        eq("Game (USA)", DiscFiles.segaSaveName("Game (USA).md", "GEN"));
        eq("Game (USA) [SMS]", DiscFiles.segaSaveName("Game (USA).sms", "SMS"));
        eq("Game (USA) [GG]", DiscFiles.segaSaveName("Game (USA).zip", "GG"));
        eq("Game (USA)", DiscFiles.segaSaveName("Game (USA) (Disc 2).cue", "SCD"));
        eq("Game (USA)", DiscFiles.segaSaveName("Game (USA).zip", null));

        // the BIOS a Sega CD disc asks for, in 2048-byte and raw sectors
        byte[] iso = new byte[2352], raw = new byte[2352];
        iso[0x20B] = 0x7A;
        for (int i = 1; i <= 10; i++) raw[i] = (byte) 0xFF;
        raw[16 + 0x20B] = (byte) 0xA1;
        eq("bios_CD_U.bin", DiscFiles.segaCdBios(iso));
        eq("bios_CD_J.bin", DiscFiles.segaCdBios(raw));
        iso[0x20B] = 0x64;
        eq("bios_CD_E.bin", DiscFiles.segaCdBios(iso));
        eq(null, DiscFiles.segaCdBios(new byte[2352]));
        eq(null, DiscFiles.segaCdBios(new byte[20]));
        eq(null, DiscFiles.segaCdBios(null));
        eq(true, DiscFiles.segaCdBiosImage(with(128 << 10, 0x100, "SEGA")));
        eq(false, DiscFiles.segaCdBiosImage(with(64 << 10, 0x100, "SEGA")));
        eq(true, DiscFiles.ps1BiosSize(524288));
        eq(false, DiscFiles.ps1BiosSize(131072));
        eq(true, DiscFiles.chd(with(16, 0, "MComprHD")));
        eq(false, DiscFiles.chd(with(16, 0, "CISO")));
        eq(true, DiscFiles.blank(new byte[4]));
        eq(false, DiscFiles.blank(new byte[] {0, 1}));

        // a file beside another, by its document id
        eq("primary:Games/PS1", DiscFiles.folderOf("primary:Games/PS1/A.cue"));
        eq("primary:", DiscFiles.folderOf("primary:A.cue"));
        eq(null, DiscFiles.folderOf("1234"));
        eq("primary:Games/A.bin", DiscFiles.beside("primary:Games", "A.bin"));
        eq("primary:A.bin", DiscFiles.beside("primary:", "A.bin"));
        eq("/storage/emulated/0/Games/A.cue", DiscFiles.plainPath("primary:Games/A.cue", "/storage/emulated/0"));
        eq("/storage/12AB-34CD/A.cue", DiscFiles.plainPath("12AB-34CD:A.cue", "/storage/emulated/0"));
        eq(null, DiscFiles.plainPath("msf:12", "/storage/emulated/0"));
        System.out.println("ok");
    }
}
