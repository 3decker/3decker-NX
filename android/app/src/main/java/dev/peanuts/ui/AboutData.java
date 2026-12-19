package dev.peanuts.ui;

/**
 * What About › Credits and Licenses list, with where each opens (its GitHub page or its notice). The README's credits are the source: the makers of the
 * three projects Peanuts Native stands on, up to ten of its contributors, and the notices of android/NOTICE.md and
 * dm/third_party/README.md for the parts the app carries. peanuts/tests/test_peanuts_cracked.py checks the contributors against peanuts/contributors.tsv.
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
    static final String UPSTREAM = "https://github.com/igawa6/peanuts-native";   // 3DECKER-NX: Peanuts Native, the project this fork is based on
    static final String SITE = "https://peanuts-native.dev";   // the website
    static final String MIRROR = "https://git.peanuts-native.dev/igawa6/peanuts-native";   // the project's own Forgejo, kept if GitHub is unavailable
    static final String CONTRIBUTORS = UPSTREAM + "/graphs/contributors";

    /** The makers: name, project, page */
    static final String[][] MADE_BY = {
            {"3decker", "3decker-NX", "https://github.com/3decker"},   // 3DECKER-NX: this fork
            {"igawa6", "Peanuts Native", "https://github.com/igawa6"},
            {"skoghostz", "Cherry Native", "https://github.com/skoghostz"},   // 3DECKER-NX: Yoshi profile and graphics fixes from Cherry Native
            {"moceure", "Banana Native", "https://git.eden-emu.dev/moceure"},
            {"seedds", "nxnative", "https://github.com/seedds"},
    };

    /** The contributors named on the page, ten at most, from peanuts/contributors.tsv; "Everyone on GitHub" has the rest */
    static final String[] CONTRIBUTED = {"davdxpx", "intermission88", "tapionallanaire", "g0giberry", "rossmessing", "zeedif", "Alliance-Sky", "Sed-El"};   // PEANUTS: peanuts/contributors.tsv

    /** Built on: name, what it is, its license, its page */
    static final String[][] BUILT_ON = {
            {"Banana Native", "moceure", "GPL-3.0-or-later", "https://git.eden-emu.dev/moceure/BananaNative"},
            {"nxnative", "seedds", "MIT", "https://github.com/seedds/nxnative"},
            {"Eden Duo", "The companions' runtime", "Its notice", "https://github.com/igawa6/eden-duo"},
            {"All notices", "This app's license notice", "Read", REPO + "/blob/main/android/NOTICE.md"},
    };

    /** In the app: name, what it does here, its license, its notice */
    static final String[][] THIRD_PARTY = {
            {"Frame generation", "From Eden and lsfg-vk", "GPL-3.0-or-later", REPO + "/blob/main/android/NOTICE.md"},
            {"MaliPeanutGPT", "The Mali APK's Switch 1 engine, through Cherry Native", "MIT", REPO + "/blob/main/android/NOTICE.md"},   // 3DECKER-NX
            {"Dolphin", "GameCube and Wii games", "GPL-2.0-or-later", REPO + "/blob/main/android/gclib/README.md"},   // 3DECKER
            {"Cemu (SSimco's Android port)", "Wii U games", "MPL-2.0", REPO + "/blob/main/android/wiiulib/README.md"},   // 3DECKER
            {"Azahar", "Nintendo 3DS games", "GPL-3.0-or-later", REPO + "/blob/main/android/3dslib/README.md"},   // 3DECKER
            {"FidelityFX FSR 1", "The FSR upscaler", "MIT", REPO + "/blob/main/dm/third_party/README.md"},
            {"libadrenotools", "Loads a custom GPU driver", "BSD-2", REPO + "/blob/main/dm/third_party/README.md"},
            {"Zstandard", "Unpacks the shader library", "BSD", REPO + "/blob/main/dm/third_party/README.md"},
            {"Noto Sans", "The font games fall back to", "OFL-1.1", REPO + "/blob/main/dm/third_party/README.md"},
            {"Ryujinx", "Shader translation, the default Miis", "MIT", REPO + "/blob/main/dm/third_party/README.md"},
            {"nx2android", "Some fixes, adapted", "MIT", "https://github.com/shirai91/nx2android"},
            {"vee", "The Miis' colours and face layout", "MIT", "https://github.com/j0lol/vee"},
            {"bcdec", "Unpacks the Mii parts' textures", "MIT", "https://github.com/iOrange/bcdec"},
            {"AmiiboAPI", "Every amiibo's name, use and picture", "MIT", "https://github.com/N3evin/AmiiboAPI"},
            {"ACNH 60 FPS + SpeedFix", "tmouh's 60 fps for Animal Crossing", "CC BY-NC 4.0", "https://github.com/tmouh/acnh-60fps"},
    };
}
