package dev.nxnative.android;

import java.util.List;
import java.util.Set;

/** ReportList (this phone's reports) on the JVM: each check printed as "name<TAB>value". Run by dm/tools/tests/test_report_list.py. */
public final class ReportListJvmTest {
    private static final String A = "0100000000010000", B = "0100000000020000";

    private static String n(ReportList.Entry e) { return e == null ? "none" : e.n; }
    private static void ask(String name, String kept, String tid, String version, int seconds, boolean left, String... asked) {
        System.out.println(name + "\t" + n(ReportList.worksNow(kept, tid, version, seconds, left, Set.of(asked))));
    }

    public static void main(String[] args) {
        String report = "format: 1\ncategory: performance\nrating: 2\nproblem: sound\ngame: A (x) (" + A + ")\napp: 3decker-NX 1.8.0 standard (abc)";
        System.out.println("line\t" + ReportList.line("9", "k", report));
        System.out.println("line answer\t" + ReportList.line("9", "k", "category: works\nfollow_up: fixed\ngame: A (" + A + ")"));
        System.out.println("line question\t" + ReportList.line("9", "k", "category: question") + " " + ReportList.line("9", "k", null));
        String old = "7|k|" + A + "|crash", kept = "12|k|" + A + "|works|1.8.0|\n11|k|" + A + "|graphics|1.8.0|\n10|k|" + B + "|crash|1.8.0|\n9|k|" + A + "|crash|1.7.4|\n8|k||question\nbad\n" + old + "\n6|k|" + A;
        System.out.println("parse\t" + ReportList.parse(kept).size() + ReportList.parse(null).size());
        System.out.println("earlier\t" + n(ReportList.earlier(kept, A, "crash")) + " " + n(ReportList.earlier(kept, A, "build")) + " " + n(ReportList.earlier(kept, B, "crash")) + " "
                + n(ReportList.earlier(kept, A, "works")) + " " + n(ReportList.earlier(kept, "", "crash")) + " " + n(ReportList.earlier(null, A, "crash")));
        ask("asks", kept, A, "1.8.1", 600, true);
        ask("same version only", kept, B, "1.8.0", 600, true);
        ask("an older app's line", old, A, "1.8.0", 600, true);
        ask("too short", kept, A, "1.8.1", 300, true);
        ask("it closed", kept, A, "1.8.1", 900, false);
        ask("asked", old, A, "1.8.1", 900, true, "7");
        ask("an answer", "9|k|" + A + "|crash|1.8.0|followup", A, "1.8.1", 900, true);
        ask("another game", old, B, "1.8.1", 900, true);
        ask("works", "9|k|" + A + "|works|1.7.0|", A, "1.8.1", 900, true);
        System.out.println("same\t" + ReportList.same(kept, ReportList.parse(old).get(0), "1.8.0"));
        System.out.println("older\t" + ReportList.older("1.7.4", "1.8.0") + ReportList.older("1.8.0", "1.8.0") + ReportList.older("1.10.0", "1.9.0") + ReportList.older("1.8", "1.8.1-test") + ReportList.older("", "1.8.0"));
        ReportList.Entry sound = new ReportList.Entry("9|k|" + A + "|performance|1.8.0|sound"), build = new ReportList.Entry("9|k|" + A + "|build");
        System.out.println("kind\t" + ReportList.kind(sound, "same") + " " + ReportList.kind(sound, "fixed") + " " + ReportList.kind(build, "better") + " " + ReportList.kind(new ReportList.Entry(old), "same"));
        for (ReportList.Entry e : List.of(sound, build, new ReportList.Entry(old), new ReportList.Entry("9||x|graphics"), new ReportList.Entry("9||x|performance"))) System.out.println("text\t" + ReportList.told(e));
        for (String k : List.of(ReportList.QUESTION, ReportList.REPORT, ReportList.NEWS)) for (String w : List.of("Can you try?", "Fixed: https://x.y/?a=1")) {
            System.out.println("text\t" + ReportList.title(k, w)); System.out.println("text\t" + ReportList.heading(k, w)); System.out.println("text\t" + ReportList.notice(k, w));
        }
        System.out.println("report title\t" + ReportList.title(ReportList.REPORT, "Can you try?") + "|" + ReportList.title(ReportList.REPORT, "It is fixed. https://x.y/?a=1") + "|" + ReportList.title(ReportList.NEWS, "Fixed?"));
        System.out.println("kindOf\t" + ReportList.kindOf("news", "crash") + " " + ReportList.kindOf("", "crash") + " " + ReportList.kindOf("", "question") + " " + ReportList.kindOf("question", ""));
        System.out.println("shows\t" + ReportList.shows("news", "works") + ReportList.shows("news", "crash") + ReportList.shows("report", "works"));
        System.out.println("still\t" + ReportList.still("1.8.0", " it closes ").replace('\n', '|') + " " + ReportList.still("1.8.0", "").replace('\n', '|'));
        System.out.println("reasons\t" + ReportList.reasons(new boolean[] {true, false, true, false, false, true}) + "|" + ReportList.reasons(new boolean[6]) + "|");
        for (String w : ReportList.REASON_WORDS) System.out.println("text\t" + w);
        for (String w : ReportList.ANSWER_WORDS) System.out.println("text\t" + w);
        System.out.println("sound report\t" + Feedback.report(Feedback.Kind.SOUND, 2, java.util.Map.of()).replace('\n', '|') + " " + Feedback.Kind.of("performance") + " " + Feedback.title(Feedback.Kind.SOUND, "G", "A", null, 2));
        for (ReportHints.Question q : ReportHints.questions(Feedback.Kind.SOUND)) { System.out.println("text\t" + q.words); for (String x : q.answers) System.out.println("text\t" + x); }
    }
}
