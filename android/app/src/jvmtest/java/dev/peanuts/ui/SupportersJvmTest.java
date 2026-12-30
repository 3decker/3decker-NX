package dev.peanuts.ui;

import java.io.FileInputStream;

/** 3DECKER-NX: Supporters, run by tools/release/test_supporters.py: the names the app reads from the asset in args[0], one on each line */
public final class SupportersJvmTest {
    public static void main(String[] a) throws Exception {
        java.io.PrintStream out = new java.io.PrintStream(System.out, true, "UTF-8");
        try (FileInputStream in = new FileInputStream(a[0])) { for (String n : Supporters.read(in)) out.println("name " + n); }
        out.println("ok");
    }
}
