package dev.peanuts.users;

import android.content.Context;
import android.util.Log;

import dev.nxnative.android.Users;

import java.util.ArrayList;
import java.util.List;

/**
 * Upstream's users (dev.nxnative.android.Users), called directly, so the console's users stay where upstream keeps them (its preferences, DM_USERS / DM_USER
 * for the host) for Settings › Users. Every failure is logged and answered as the page can still show.
 */
public final class UsersPort {
    private UsersPort() {}

    public static final int MAX = 8;
    /** The first user, the host's fixed one (its save is the game's save folder every earlier run used): it can be renamed, never removed */
    public static final String FIRST = "78626c000000000153574e4154495645";

    public static final class User {
        public final String uid, name;
        User(String uid, String name) { this.uid = uid; this.name = name; }
        public boolean first() { return FIRST.equals(uid); }
    }

    /** The users, the first always the fixed one; on a failure the fixed one alone, so the page still shows */
    public static List<User> list(Context c) {
        List<User> out = new ArrayList<>();
        try {
            for (Users.User u : Users.list(c)) out.add(new User(u.uid, u.name));
        } catch (RuntimeException e) { Log.w("peanuts", "Users.list", e); }
        if (out.isEmpty()) out.add(new User(FIRST, "Player"));
        return out;
    }

    /** The user games start with when nobody is asked */
    public static String defaultUid(Context c) {
        try { return Users.defaultUid(c); }
        catch (RuntimeException e) { return FIRST; }
    }

    public static void setDefault(Context c, String uid) { run("setDefault", () -> Users.setDefault(c, uid)); }

    /** A name as the console keeps it (Users.clean): trimmed, at most 32 bytes; "" when nothing is left */
    public static String clean(String name) {
        try { return Users.clean(name); }
        catch (RuntimeException e) { return name == null ? "" : name.trim(); }
    }

    /** A new user with a fresh ID; null when there are already eight or it failed */
    public static User add(Context c, String name) {
        try {
            Users.User u = Users.add(c, name);
            return u == null ? null : new User(u.uid, u.name);
        } catch (RuntimeException e) { Log.w("peanuts", "Users.add", e); return null; }
    }

    public static void rename(Context c, String uid, String name) { run("rename", () -> Users.rename(c, uid, name)); }

    /** Removes a user (never the first); its saves stay on the phone */
    public static void remove(Context c, String uid) { run("remove", () -> Users.remove(c, uid)); }

    private static void run(String name, Runnable r) {
        try { r.run(); } catch (RuntimeException e) { Log.w("peanuts", "Users." + name, e); }
    }
}
