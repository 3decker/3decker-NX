package dev.peanuts.ui;

/** PageFault on the JVM (peanuts/tests/test_page_guard.py) */
public final class PageFaultJvmTest {
    public static void main(String[] args) {
        try { Object o = new int[2][new java.util.ArrayList<>(java.util.List.of(1)).indexOf(5)]; } catch (RuntimeException e) { System.out.println("own\t" + PageFault.where(e)); }
        try { java.util.List.of(1).get(3); } catch (RuntimeException e) { System.out.println("library\t" + PageFault.where(e)); }
        RuntimeException none = new IllegalStateException("/storage/x"); none.setStackTrace(new StackTraceElement[0]);
        System.out.println("none\t" + PageFault.where(none));
    }
}
