package dev.nxnative.android;

import java.util.List;

/** Replies (the team's answers to a player's comment) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_team_replies.py. */
public final class RepliesJvmTest {
    private static final long D = 24L * 3600 * 1000, T = 1_798_500_000_000L;
    private static void say(String name, Object v) { System.out.println(name + "\t" + String.valueOf(v).replace("\n", "|").replace("\t", "~")); }

    private static Replies.Reply reply(int n, boolean opinion, String about, String... words) {
        Replies.Reply r = new Replies.Reply();
        r.n = n; r.opinion = opinion; r.day = "2026-12-28"; r.about = about;
        for (int i = 0; i < words.length; i += 2) r.text(words[i], words[i + 1]);
        return r;
    }

    public static void main(String[] args) {
        String id = "0123456789abcdef0123456789abcdef";
        say("may", Replies.mayHave(id, "Hola") + " " + Replies.mayHave(id, null) + " " + Replies.mayHave(id, "") + " " + Replies.mayHave("", "Hola"));
        say("time", Replies.time(0, 0, T) + " " + Replies.time(T, T, T + D - 1) + " " + Replies.time(T, T, T + D) + " " + Replies.time(T + 9 * D, T, T + D) + " " + Replies.time(T, T, T + 180 * D));
        say("body", Replies.body(id, "", 0) + Replies.body("", id, 7) + Replies.body(id, id, 7));
        List<Replies.Reply> all = Replies.read("");
        say("empty", all.size() + " " + Replies.last(all) + " " + Replies.next(all) + " [" + Replies.write(all) + "]");
        String hard = "línea 1\nlínea 2\ty \\n una barra \\";
        Replies.add(all, reply(3, true, "", "any", hard), "mi comentario");
        Replies.add(all, reply(5, false, "suyo", "es", "Gracias", "en", "Thanks", "fr", "Merci"), "otro");
        Replies.add(all, reply(5, false, "", "es", "otra vez"), null);
        Replies.add(all, reply(6, false, ""), null);
        Replies.add(all, reply(0, false, "", "es", "sin número"), null);
        String kept = Replies.write(all);
        List<Replies.Reply> back = Replies.read(kept + "\nnot one of ours\n");
        say("kept", back.size() + " " + Replies.last(back) + " " + back.get(0).text("es").equals(hard) + " " + back.get(0).about + " " + back.get(1).about + " " + back.get(0).opinion + back.get(1).opinion);
        say("same", Replies.write(back).equals(kept));
        say("language", back.get(1).text("es") + " " + back.get(1).text("pt") + " " + back.get(1).text("en"));
        say("next", Replies.next(back).n);
        back.get(0).seen = true;
        back = Replies.read(Replies.write(back));
        say("then", Replies.next(back).n);
        back.get(1).seen = true;
        say("none", Replies.next(back));
        for (int i = 10; i < 50; i++) Replies.add(back, reply(i, true, "", "any", "x"), null);
        back = Replies.read(Replies.write(back));
        say("newest", back.size() + " " + back.get(0).n + " " + Replies.last(back));
        say("quote", Replies.quote(" hola ") + " " + Replies.quote("a".repeat(299) + "😀" + "b").equals("“" + "a".repeat(299) + "…”") + " " + Replies.quote("a".repeat(300)).length());
    }
}
