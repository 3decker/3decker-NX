package dev.nxnative.android;

import java.util.HashSet;
import java.util.Set;

/**
 * 3DECKER-NX: one post of the same thing at a time. Reports #512 and #513 were one report sent twice, 5 seconds apart: while a post is on its way, the same one again (a
 * second tap, the form opened once more) is not sent. Different words, facts or log make another post, which goes; a post that ended, well or not, may be sent again (the
 * Worker answers a repeated one with the first one's number). Pure Java, no Android.
 */
final class SendOnce {
    private SendOnce() {}

    private static final Set<String> going = new HashSet<>();

    static String key(String... parts) {
        StringBuilder b = new StringBuilder();
        for (String p : parts) { String s = p == null ? "" : p; b.append(s.length()).append(':').append(s); }
        return b.toString();
    }

    /** True: send it, and call end when it ended. False: the same one is on its way */
    static synchronized boolean begin(String key) { return going.add(key); }

    static synchronized void end(String key) { going.remove(key); }
}
