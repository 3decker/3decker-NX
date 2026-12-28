package dev.nxnative.android;

/** Prints WorksMatch's answer for each argument: "f:GPU" its family, "d:driver" its short name (dm/tools/tests/test_works_for.py) */
public final class WorksMatchJvmTest {
    public static void main(String[] a) {
        StringBuilder s = new StringBuilder();
        for (String x : a) s.append(x.startsWith("f:") ? WorksMatch.family(x.substring(2)) : WorksMatch.driverName(x.substring(2))).append('\n');
        System.out.print(s);
    }
}
