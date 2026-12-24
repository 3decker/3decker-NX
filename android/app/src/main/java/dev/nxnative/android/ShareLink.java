package dev.nxnative.android;

/**
 * 3DECKER-NX: the link a player passes to a friend (ShareApp): the project's page, which helps to pick the APK for the friend's phone. Each way to share has its own link
 * (?s=), so the page can count visits by way; nothing about who shared or who opened it. Pure Java, no Android.
 */
final class ShareLink {
    private ShareLink() {}

    static final String PAGE = "https://3decker.github.io/3decker-NX/";
    /** What a person reads or types: the same page, not counted by way */
    static final String SHOWN = "3decker.github.io/3decker-NX";
    /** The ways to share, as the page and the Worker's /hit know them (tools/reports/worker/hit.js) */
    static final String SHARE = "app", COPY = "copiar", QR = "qr";
    static final long QUIET_MS = 30L * 24 * 3600 * 1000;

    static String link(String way) { return PAGE + "?s=" + way; }

    /** The body of the count of one tap: what and which way, nothing else */
    static String tap(String way) { return "{\"what\":\"tap\",\"ch\":\"" + way + "\"}"; }

    /** Whether the thank-you after an opinion offers to share: not for 30 days after Not now (notNowAt: when that was, 0: never) */
    static boolean offer(long notNowAt, long now) { return notNowAt == 0 || now - notNowAt >= QUIET_MS || notNowAt - now > QUIET_MS; }   // the last: the clock was ahead

    /** The QR code of link(QR): version 3, level M, 29 rows of 29 modules, the leftmost in bit 28 (made once with segno and read back; test_opinion.py holds the link to it) */
    static final int SIDE = 29, QUIET = 4;
    private static final int[] ROWS = {
            0x1fcbff7f, 0x10596641, 0x1743175d, 0x174b165d, 0x17588e5d, 0x10456b41, 0x1fd5557f, 0x000adf00,
            0x1549b812, 0x1d37f1c9, 0x17e5c927, 0x1b0bfe62, 0x05f4ffcb, 0x059541c9, 0x06e119fb, 0x09accf0a,
            0x117b8ccb, 0x040edd4d, 0x16554c53, 0x0e01feca, 0x10e49bf0, 0x001cdb17, 0x1fc8c35b, 0x1044891b,
            0x175579f0, 0x174c19b7, 0x175c4339, 0x1041cf5a, 0x1fd55b1b};

    /** A dark module; the quiet zone around the code (x or y outside it) is light */
    static boolean dark(int x, int y) { return x >= 0 && y >= 0 && x < SIDE && y < SIDE && (ROWS[y] >> (SIDE - 1 - x) & 1) == 1; }
}
