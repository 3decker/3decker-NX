package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;

/** GameOrder on the JVM (dm/tools/tests/test_android_all_consoles_sort.py): "ok", or what differs. The JVM's collator is not Android's (ICU), so only what both must hold is asked */
public final class GameOrderJvmTest {
    private static final class G {
        final String name; final long last;
        G(String name, long last) { this.name = name; this.last = last; }
    }

    /** The names in the order wanted; sorted back to it from several shuffles */
    private static void names(String lang, String... want) {
        for (int seed = 0; seed < 8; seed++) {
            List<String> l = new ArrayList<>(Arrays.asList(want));
            Collections.shuffle(l, new Random(seed));
            l.sort(GameOrder.names(lang));
            same(lang, l, Arrays.asList(want));
        }
    }

    private static void same(String what, List<String> got, List<String> want) {
        if (!got.equals(want)) { System.out.println(what + ": got " + got + ", want " + want); System.exit(1); }
    }

    private static List<String> order(boolean recent, String lang, G... games) {
        List<G> l = new ArrayList<>(Arrays.asList(games));
        l.sort(GameOrder.<G>order(recent, lang, g -> g.name, g -> g.last));
        List<String> out = new ArrayList<>();
        for (G g : l) out.add(g.name);
        return out;
    }

    public static void main(String[] args) {
        // accents and case, in every language of the app; by codes É, Á and Ō come after Z
        for (String lang : new String[] {"", "es", "pt", "fr", "id", "ko", "th", "ar", "vi", "ru"})
            names(lang, "1942", "Ángel", "avatar", "Écho", "Echoes", "Ikaruga", "Ōkami", "Pokémon", "Zelda");
        names("", "E\u0301cho", "Echoes", "Zelda");           // the accent apart
        names("es", "Nube", "Ñandú", "Ocarina");             // ñ is a letter of its own in Spanish
        names("fr", "Ça ira", "Celeste", "Œil", "Zelda");
        names("ar", "أسد", "بطل", "تنين", "ياقوت");   // (an alef with its hamza sorts as an alef on Android only)
        names("ko", "가면", "나루토", "마리오", "포켓몬", "하늘");
        names("th", "กบ", "มด", "แมว", "ยักษ์", "เรือ");      // by the consonant, not the vowel written before it
        names("", "Mario", "ゼルダ", "仁王");   // other scripts after the Latin ones

        G never = new G("Ábaco", 0), old = new G("Zelda", 10), now = new G("Mario", 99), none = new G("Banjo", 0);
        same("last played", order(true, "es", none, old, never, now), Arrays.asList("Mario", "Zelda", "Ábaco", "Banjo"));
        same("name", order(false, "es", old, none, now, never), Arrays.asList("Ábaco", "Banjo", "Mario", "Zelda"));
        if (GameOrder.names("").compare("Mario", "mario") == 0 || GameOrder.names("").compare("A B", "AB") == 0) { System.out.println("two names without a fixed order"); System.exit(1); }
        System.out.println("ok");
    }
}
