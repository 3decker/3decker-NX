package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/** CompatList (the compatible games list's tables) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_android_compat_list.py. */
public final class CompatListJvmTest {
    public static void main(String[] args) {
        String games = "# comment\nid\tconsole\tname\tversions\tstatus\twhy\tadded\n"
                + "0100AAAA00010000\tSwitch 1\tGame A\t1.0.0 1.2.0\ttested\tteam\t1.4.0-\n"
                + "0400BBBB00020000\tSwitch 2\tGame B\tv0\texperimental\tbring-up\t2.0.4\n";
        String community = CompatList.COMMUNITY_MARK + " per game. Snapshot 2026-12-22.\n"
                + "id\tconsole\tname\tworks\tproblems\tfails\tstars\tfps\tlast\tgpus\tdevices\telsewhere_yes\telsewhere_no\tother_works\tother_fails\n"
                + "0100AAAA00010000\tSwitch 1\tGame A\t5\t1\t0\t4.6\t52\t1.6.3\tAdreno 740, Adreno 750\tAYN Thor\t0\t0\t0\t0\n"
                + "-\tWii U\tSkylanders\t0\t0\t1\t-\t-\t1.6.0\t-\t-\t0\t0\t0\t0\n"
                + "-\tGameCube\tSome Cube Game\t2\t0\t0\t5.0\t60\t1.6.2\tMali-G68\t-\t0\t0\t0\t0\n";
        List<String[]> extra = new ArrayList<>();
        extra.add(new String[] {"0100cccc00030000", "Switch 1", "Game C", "bring-up"});
        extra.add(new String[] {"0100AAAA00010000", "Switch 1", "Game A again", "playable"});
        List<CompatList.Game> l = CompatList.merge(games, community, extra);
        StringBuilder b = new StringBuilder();
        for (CompatList.Game g : l) b.append(g.id).append('|').append(g.console).append('|').append(g.status).append('|').append(g.community != null).append(';');
        System.out.println("merge\t" + b);
        StringBuilder w = new StringBuilder();
        for (String typed : new String[] {"2.0.4", " v2.0.4 ", "1.4.0", "2.0.40", "", "game b", "0100aaaa", "2.0"}) {
            for (CompatList.Game g : l) if (g.ours() && CompatList.matches(g, typed)) w.append(g.id.charAt(4));
            w.append(',');
        }
        System.out.println("added\t" + CompatList.addedLine(l.get(0), "") + "|" + CompatList.addedLine(l.get(1), "es") + "|" + CompatList.addedLine(l.get(2), "pt") + "|" + w);
        System.out.println("line_en\t" + CompatList.communityLine(l.get(0).community, ""));
        System.out.println("line_es\t" + CompatList.communityLine(l.get(0).community, "es"));
        System.out.println("line_none\t" + CompatList.communityLine(null, "es"));
        System.out.println("versions\t" + CompatList.versions("1.0.0 1.2.0", "") + "|" + CompatList.versions("v0", "es") + "|" + CompatList.versions("", ""));
        System.out.println("status\t" + CompatList.statusLabel("tested", "es") + "|" + CompatList.statusLabel("weird", ""));
        System.out.println("valid\t" + CompatList.validCommunity(community) + " " + CompatList.validCommunity("<html>404</html>") + " " + CompatList.validCommunity(null)
                + " " + CompatList.validCommunity(CompatList.COMMUNITY_MARK + "\nid\tother\n"));
        System.out.println("gpus\t" + CompatList.gpus("ANGLE ((Samsung Xclipse 960) on Vulkan 1.4.304), Adreno (TM) 750, Adreno 750, Mali-G720 MC8, Adreno 740, Adreno 830", 4)
                + "|" + CompatList.gpus("-", 4));
        CompatList.Community one = new CompatList.Community();
        one.elsewhereYes = 1;
        System.out.println("one\t" + CompatList.communityLine(one, "es"));
        CompatList.Game plain = new CompatList.Game("0100DDDD00040000", "Switch 1", "Plain", "", "untested");
        System.out.println("ours\t" + CompatList.ourLabel(plain, "es", "1.7.0"));
        plain.community = new CompatList.Community();
        plain.community.works = 3; plain.community.last = "1.6.3";
        System.out.println("ours3\t" + CompatList.ourLabel(plain, "es", "1.7.0") + "|" + CompatList.ourLabel(plain, "es", "1.9.0"));
        plain.community.last = "1.7.0";
        System.out.println("unconfirmed\t" + (CompatList.unconfirmed("1.6.1", null, "es") != null) + " " + (CompatList.unconfirmed("1.7.1", plain.community, "es") != null)
                + " " + CompatList.unconfirmed("1.6.1", plain.community, "es") + " " + (CompatList.unconfirmed("1.6.1", one, "es") != null)
                + " " + CompatList.since("1.6.10", "1.6.9") + " " + CompatList.since("1.7", "1.7.0") + " " + CompatList.since("-", "1.6.1"));
        System.out.println("fold\t" + CompatList.fold("Pokémon Évolution"));
    }
}
