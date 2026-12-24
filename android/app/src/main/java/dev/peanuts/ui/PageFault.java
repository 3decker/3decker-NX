package dev.peanuts.ui;

/** 3DECKER-NX: where an exception came from, in a few words a player can send in a picture: "ArrayIndexOutOfBoundsException, Ui.java:716". No Android class: the JVM test runs it */
final class PageFault {
    private PageFault() {}

    /** The exception's name and the first place in the app's own code it passed, else the first place of all. Never its message, which can hold a path */
    static String where(Throwable e) {
        String name = e.getClass().getSimpleName();
        StackTraceElement at = null;
        for (StackTraceElement s : e.getStackTrace()) {
            if (at == null) at = s;
            if (s.getClassName().startsWith("dev.")) { at = s; break; }
        }
        return at == null || at.getFileName() == null ? name : name + ", " + at.getFileName() + ":" + at.getLineNumber();
    }
}
