package dev.peanuts.ui;

/** 3DECKER-NX: this project's donation page, opened from one row of Settings › About and from the window that shows once (DonateAsk). Neither without a page. */
public final class Kofi {
    private Kofi() {}

    /** The window that shows once on Home: false leaves only About's row */
    public static final boolean WINDOW = true;

    public static final String USER = "3decker";   // written by tools/release/kofi.py from docs/kofi.txt: not edited here

    /** The page of a Ko-fi user, or null while there is none: KOFI_USER stands for "not opened yet" */
    public static String page(String user) {
        return user == null || "KOFI_USER".equals(user) || !user.matches("[A-Za-z0-9_]{1,50}") ? null : "https://ko-fi.com/" + user;
    }
}
