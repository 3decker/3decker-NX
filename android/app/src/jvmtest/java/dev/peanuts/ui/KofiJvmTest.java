package dev.peanuts.ui;

/** 3DECKER-NX: Kofi, run by tools/release/test_kofi.py: no page, so no row in About, until there is a real user. Prints this build's page */
public final class KofiJvmTest {
    public static void main(String[] a) {
        for (String no : new String[] {null, "", "KOFI_USER", " ", "a b", "a/b", "../x", "a?b", "https://ko-fi.com/a", "é"})
            if (Kofi.page(no) != null) throw new AssertionError("a page for " + no);
        if (!"https://ko-fi.com/some_user1".equals(Kofi.page("some_user1"))) throw new AssertionError(Kofi.page("some_user1"));
        System.out.println("page " + Kofi.page(Kofi.USER));
    }
}
