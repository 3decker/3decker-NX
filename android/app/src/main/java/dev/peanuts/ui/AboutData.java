package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import dev.nxnative.android.BuildConfig;

/**
 * What About › Licenses lists, with where each opens: its licence or notice text in the APK (LegalText.ASSET, shown without a connection), else its page. NOTICE,
 * android/NOTICE.md and dm/third_party/README.md are the source: the projects this app stands on, the parts it carries, the makers and up to ten contributors.
 * 3DECKER-NX: the other projects are named here and in NOTICE only, never in the app's other pages. peanuts/tests/test_peanuts_cracked.py checks the contributors
 * against peanuts/contributors.tsv.
 */
public final class AboutData {   // 3DECKER: public for REQUEST_GAME (MainActivity)
    private AboutData() {}

    static final String REPO = "https://github.com/3decker/3decker-NX";   // 3DECKER-NX: this fork's repository
    /** 3DECKER: where players ask for a game: a new post in Discussions › Ideas, its form (.github/DISCUSSION_TEMPLATE/ideas.yml) set to a game request (game
     * requests are not taken as issues, .github/ISSUE_TEMPLATE/config.yml) */
    public static final String REQUEST_GAME = REPO + "/discussions/new?category=ideas";

    /**
     * 3DECKER-NX: REQUEST_GAME with the form filled in (.github/DISCUSSION_TEMPLATE/ideas.yml's field ids: game, title_id, version, console), so a request names
     * the game exactly: the title "[Game request] name", the game, its title ID. Null or empty values are left out
     */
    public static String requestGame(String name, String titleId, String version, String console) {
        StringBuilder u = new StringBuilder(REQUEST_GAME);
        String n = name == null ? "" : name.replaceAll("(?i)\\.(nsp|xci|nup|nsz|xcz)$", "").replaceAll("\\s*\\[[0-9A-Fa-f]{16}\\].*$", "").trim();
        if (!n.isEmpty()) u.append("&title=").append(enc("[Game request] " + n)).append("&game=").append(enc(n));
        if (titleId != null && !titleId.isEmpty()) u.append("&title_id=").append(enc(titleId));
        if (version != null && !version.isEmpty()) u.append("&version=").append(enc(version));
        if (console != null && !console.isEmpty()) u.append("&console=").append(enc(console));
        return u.toString();
    }

    private static String enc(String s) {
        try { return java.net.URLEncoder.encode(s, "UTF-8").replace("+", "%20"); } catch (java.io.UnsupportedEncodingException e) { return s; }
    }
    static final String UPSTREAM = "https://github.com/igawa6/peanuts-native";   // 3DECKER-NX: Peanuts Native, the project this fork is based on (Credits' contributors)
    static final String CONTRIBUTORS = UPSTREAM + "/graphs/contributors";

    /** 3DECKER-NX: the texts in the APK (LegalText) */
    private static final String A = LegalText.ASSET + "licenses/";
    static final String GPL = A + "GPL-3.0.txt", NOTICE = A + "NOTICE.txt", ANDROID_NOTICE = A + "android-NOTICE.md", MIT = A + "MIT-nxnative-BananaNative.txt";
    private static final String T = A + "third_party/";

    /** The makers: name, project, page */
    static final String[][] MADE_BY = {
            {"3decker", "3decker-NX", "https://github.com/3decker"},   // 3DECKER-NX: this fork
            {"igawa6", "Peanuts Native", "https://github.com/igawa6"},
            {"skoghostz", "Cherry Native", "https://github.com/skoghostz"},   // 3DECKER-NX: Yoshi profile and graphics fixes from Cherry Native
            {"moceure", "Banana Native", "https://git.eden-emu.dev/moceure"},
            {"seedds", "nxnative", "https://github.com/seedds"},
            {"Link-248", "Asterwake", "https://github.com/Link-248"},   // 3DECKER-NX: the Switch 2 engine
    };

    /** The contributors named on the page, ten at most, from peanuts/contributors.tsv; "Everyone on GitHub" has the rest */
    static final String[] CONTRIBUTED = {"davdxpx", "intermission88", "tapionallanaire", "g0giberry", "rossmessing", "zeedif", "Alliance-Sky", "Sed-El"};   // PEANUTS: peanuts/contributors.tsv

    /** This app and what it is built on: name, what it is, its license, its text (in the APK) or page */
    static final String[][] BUILT_ON = {
            {"3decker-NX", "This app, © 2026 3decker and contributors", "GPL-3.0-or-later", GPL},
            {"Copyright notices", "Who made each part, and its license", "Read", NOTICE},
            {"Android build notices", "Every part the app carries", "Read", ANDROID_NOTICE},
            {"Peanuts Native", "igawa6, davdxpx and contributors", "GPL-3.0-or-later", GPL},
            {"Cherry Native", "skoghostz", "GPL-3.0-or-later", GPL},
            {"Banana Native (ported parts)", "seedds, Swap2-Native contributors, EddizEge", "MIT", MIT},   // NOTICE: the BananaNative ports are MIT
            {"nxnative", "seedds", "MIT", MIT},
            {"Asterwake", "The Switch 2 engine, by Link-248 and contributors", "GPL-3.0-or-later", A + "switch2-engine-NOTICE.md"},
            {"Eden Duo", "The companions' runtime", "Its notice", "https://github.com/igawa6/eden-duo"},
            {"Other libraries", "The Java, Kotlin and native libraries in this app, their licenses and source code", "Read", A + "other-libraries.txt"},   // 3DECKER-NX: made by the build (android/licenses)
            {"All license texts", "Every license and notice in this app", "Read", A},
    };

    /** In the app: name, what it does here, its license, its text (in the APK) or page */
    static final String[][] THIRD_PARTY = {
            {"Frame generation", "From Eden and lsfg-vk", "GPL-3.0-or-later", T + "dm/gfx/vk_android/lsfg/LICENSE.md"},
            {"ZeroFG", "Built-in frame generation", "GPL-2.0-or-later", T + "dm/peanuts/third_party/zerofg/LICENSE-GPL-2.0"},   // 3DECKER-NX
            {"MaliPeanutGPT", "The Mali APK's Switch 1 engine, through Cherry Native", "MIT", ANDROID_NOTICE},   // 3DECKER-NX
            {"Dolphin", "GameCube and Wii games", "GPL-2.0-or-later", A + "dolphin-GPL-2.0.txt"},   // 3DECKER
            {"Cemu (SSimco's Android port)", "Wii U games", "MPL-2.0", A + "cemu-MPL-2.0.txt"},   // 3DECKER
            {"Azahar", "Nintendo 3DS games, by the Azahar and Citra projects", "GPL-3.0-or-later", GPL},   // 3DECKER
            {"mGBA", "Game Boy, Game Boy Color and Game Boy Advance games, by endrift and the mGBA contributors", "MPL-2.0", A + "mgba-MPL-2.0.txt"},   // 3DECKER-NX
            {"blip_buf (in mGBA)", "mGBA's sound resampler", "LGPL-2.1-or-later", A + "mgba-blip_buf-LGPL-2.1.txt"},   // 3DECKER-NX
            {"inih (in mGBA)", "mGBA's settings reader", "BSD-3-Clause", A + "mgba-inih-BSD-3.txt"},   // 3DECKER-NX
            {"LibretroDroid", "Runs the Game Boy emulator in the app, by Filippo Scognamiglio", "GPL-3.0-or-later", GPL},   // 3DECKER-NX
            {"RadialGamePad", "The Game Boy's on-screen buttons, by Filippo Scognamiglio", "GPL-3.0-or-later", GPL},   // 3DECKER-NX
            {"Oboe (in LibretroDroid)", "The Game Boy's sound output", "Apache-2.0", A + "oboe-Apache-2.0.txt"},   // 3DECKER-NX
            {"libretro-common (in LibretroDroid)", "File helpers", "MIT", A + "libretro-common-MIT.txt"},   // 3DECKER-NX
            {"melonDS DS", "Nintendo DS games, by Jesse Talavera-Greenberg, around melonDS by the melonDS team (with the projects listed in its license file)", "GPL-3.0-or-later", A + "melondsds-LICENSE.txt"},   // 3DECKER-NX
            {"Mupen64Plus-Next", "Nintendo 64 games, by the Mupen64Plus team, M4xw and the libretro team", "GPL-2.0-or-later", A + "mupen64plus-GPL-2.0.txt"},   // 3DECKER-NX
            {"Libraries in Mupen64Plus-Next", "paraLLEl-RDP and paraLLEl-RSP by Hans-Kristian Arntzen, GNU Lightning, CXD4, zlib, minizip, xxHash and others", "LGPL-3.0-or-later", A + "n64-libraries.txt"},   // 3DECKER-NX
            {"Nestopia", "NES games, by Martin Freij, R. Danbrook, Rupert Carmichael and the libretro team", "GPL-2.0-or-later", A + "nestopia-GPL-2.0.txt"},   // 3DECKER-NX
            {"nes_ntsc (in Nestopia)", "The NES picture's TV filter, by Shay Green", "LGPL-2.1-or-later", A + "nestopia-nes_ntsc-LGPL-2.1.txt"},   // 3DECKER-NX
            {"Supafaust", "Super Nintendo games: Mednafen's snes_faust, by the Mednafen team", "GPL-2.0-or-later", A + "supafaust-GPL-2.0.txt"},   // 3DECKER-NX
            {"BlastEm", "Sega Genesis, Master System, Game Gear, Sega CD and 32X games, by Michael Pavone and the libretro team", "GPL-3.0-or-later", A + "blastem-GPL-3.0.txt"},   // 3DECKER-NX
            {"SwanStation", "PlayStation games: a fork of DuckStation as it was under the GPL, by Connor McLaughlin and the libretro team", "GPL-3.0", A + "swanstation-GPL-3.0.txt"},   // 3DECKER-NX
            {"OpenBIOS (in SwanStation)", "The PlayStation's start-up program, written anew by the PCSX-Redux authors", "MIT", A + "openbios-MIT.txt"},   // 3DECKER-NX
            {"Libraries in BlastEm and SwanStation", "libchdr, dr_flac, zlib, LZMA SDK, Zstandard, xxHash, miniz, vixl, glad, stb, libretro-common, Vulkan headers", "BSD / MIT / zlib / Apache-2.0", A + "sega-ps1-libraries.txt"},   // 3DECKER-NX
            {"PPSSPP", "PSP games, by Henrik Rydgård and the PPSSPP contributors", "GPL-2.0-or-later", A + "ppsspp-GPL-2.0.txt"},   // 3DECKER-NX
            {"FFmpeg (in PPSSPP)", "The PSP's films and music: version 3.0.2 as PPSSPP carries it, only LGPL parts", "LGPL-2.1-or-later", A + "ffmpeg-LGPL-2.1.txt"},   // 3DECKER-NX
            {"Noto Sans, Noto Serif", "The letters of PSP games: our own drawings of these fonts, by the Noto Project Authors and Adobe", "OFL-1.1", A + "noto-OFL-1.1.txt"},   // 3DECKER-NX
            {"libkirk (in PPSSPP)", "The PSP's cipher chip, written anew. xBRZ and aemu_postoffice, also in PPSSPP, are under the GPL too", "GPL-3.0-or-later", A + "psp-libraries.txt"},   // 3DECKER-NX
            {"Libraries in PPSSPP", "armips, libchdr, Zstandard, zlib, libpng, libzip, glslang, SPIRV-Cross and others", "MIT / BSD / Apache-2.0 / zlib", A + "psp-libraries.txt"},   // 3DECKER-NX
            {"Flycast", "Dreamcast games, by flyinghead and the Flycast contributors", "GPL-2.0-or-later", A + "flycast-GPL-2.0.txt"},   // 3DECKER-NX
            {"libcdio (in Flycast)", "What the disc format looks like. xBRZ and the sound chip's processor, also in Flycast, are under the GPL too", "GPL-3.0-or-later", A + "dc-libraries.txt"},   // 3DECKER-NX
            {"Libraries in Flycast", "libchdr, vixl, libzip, Zstandard, LZMA SDK, libelf, GGPO and others", "MIT / BSD / zlib", A + "dc-libraries.txt"},   // 3DECKER-NX
            {"Beetle WonderSwan", "WonderSwan and WonderSwan Color games: Mednafen's, from Dox's Cygne, by the Mednafen and libretro teams. NEC V30MZ emulator by Bryan McPhail", "GPL-2.0-or-later", A + "beetle-GPL-2.0.txt"},   // 3DECKER-NX: the credit McPhail's licence asks for
            {"Beetle NeoPop", "Neo Geo Pocket and Neo Geo Pocket Color games: Mednafen's, from NeoPop by neopop_uk, by the Mednafen and libretro teams", "GPL-2.0-or-later", A + "beetle-GPL-2.0.txt"},   // 3DECKER-NX
            {"Handy", "Atari Lynx games: by Keith Wilkins and the libretro team", "zlib", A + "small-consoles-libraries.txt"},   // 3DECKER-NX
            {"Beetle PCE Fast", "PC Engine and TurboGrafx-16 cartridge games: Mednafen's, from PC2e by Ki, by the Mednafen and libretro teams", "GPL-2.0-or-later", A + "beetle-GPL-2.0.txt"},   // 3DECKER-NX
            {"Libraries in the small consoles' emulators", "Shay Green's Blip_Buffer and T6W28_Apu, the V30MZ emulator, libretro-common", "LGPL-2.1-or-later", A + "small-consoles-libraries.txt"},   // 3DECKER-NX
            {"Turnip (Mesa)", "The bundled GPU drivers", "MIT", A + "mesa-turnip-MIT.txt"},   // 3DECKER-NX
            {"FidelityFX FSR 1", "The FSR upscaler", "MIT", T + "dm/third_party/fidelityfx-fsr1/LICENSE.txt"},
            {"libadrenotools", "Loads a custom GPU driver", "BSD-2", T + "dm/third_party/libadrenotools/LICENSE"},
            {"Zstandard", "Unpacks the shader library", "BSD", T + "dm/third_party/zstd/LICENSE"},
            {"Noto Sans", "The font games fall back to", "OFL-1.1", LegalText.ASSET + "fonts/OFL.txt"},
            {"Noto Sans SC, KR, JP, TC", "The letters of Wii U games' menus, by Adobe", "OFL-1.1", A + "noto-OFL-1.1.txt"},   // 3DECKER-NX: Cemu's Cafe*.ttf
            {"Bitstream Vera Sans Mono", "The messages on GameCube and Wii games' picture, by Bitstream, Inc.", "Bitstream Vera", A + "other-libraries.txt"},   // 3DECKER-NX: Dolphin's OSD_Font.ttf
            {"Ryujinx", "Shader translation, the default Miis", "MIT", T + "dm/third_party/ryujinx/LICENSE.txt"},
            {"nx2android", "Some fixes, adapted", "MIT", "https://github.com/shirai91/nx2android"},
            {"Ounce2NX", "Options of some Switch 2 games, adapted", "MIT", "https://github.com/traumzip/Ounce2NX"},
            {"vee", "The Miis' colours and face layout", "MIT", "https://github.com/j0lol/vee"},
            {"bcdec", "Unpacks the Mii parts' textures", "MIT", "https://github.com/iOrange/bcdec"},
            {"AmiiboAPI", "Every amiibo's name, use and picture", "MIT", "https://github.com/N3evin/AmiiboAPI"},
            {"ACNH 60 FPS + SpeedFix", "tmouh's 60 fps for Animal Crossing", "CC BY-NC 4.0", T + "dm/games/01006F8002326000/speedfix60/NOTICE.md"},
    };

    /** 3DECKER-NX: the emulators of the consoles of android/app/new_consoles.tsv, listed in an APK that has them (thirdParty). Their source and our patches: ANDROID_NOTICE */
    private static final String[][] PS2 = {
            {"ARMSX2", "PlayStation 2 games, by the ARMSX2 and PCSX2 teams", "GPL-3.0-or-later", GPL},
            {"Libraries in ARMSX2", "SDL, FreeType, curl, shaderc, VIXL, SoundTouch, rcheevos and others", "LGPL-2.1-or-later", A + "ps2-libraries.txt"},
    };
    private static final String[][] SATURN = {
            {"YabaSanshiro", "Sega Saturn games, by devMiyax, from Yabause by the Yabause team", "GPL-2.0-or-later", A + "beetle-GPL-2.0.txt"},
            {"Libraries in YabaSanshiro", "Musashi, libchdr, FLAC, zlib, LZMA SDK, libretro-common", "MIT / BSD / zlib", A + "saturn-libraries.txt"},
    };
    private static final String[][] X360 = {
            {"Xenia Edge", "Xbox 360 games, by the Xenia, Xenia Canary and Xenia Edge projects, with the libretro core by WizzardSK", "BSD-3-Clause", A + "x360-libraries.txt"},
            {"The libretro core of Xenia Edge", "What joins the emulator to the app", "GPL-2.0-or-later", A + "beetle-GPL-2.0.txt"},
    };

    /** THIRD_PARTY and the emulators of the new consoles this APK has */
    static List<String[]> thirdParty() {
        List<String[]> l = new ArrayList<>(Arrays.asList(THIRD_PARTY));
        if (BuildConfig.NX_PS2) l.addAll(Arrays.asList(PS2));
        if (BuildConfig.NX_SATURN) l.addAll(Arrays.asList(SATURN));
        if (BuildConfig.NX_X360) l.addAll(Arrays.asList(X360));
        return l;
    }
}
