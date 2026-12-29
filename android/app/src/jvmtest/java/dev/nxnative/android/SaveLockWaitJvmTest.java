package dev.nxnative.android;

import java.io.File;

/**
 * SaveLockWait against a lock another process holds (dm/tools/tests/test_android_save_lock_wait.py):
 * <ul>
 * <li>{@code hold <save> <ms>}: takes the save's lock, prints "held", keeps it ms milliseconds and exits (the process ending lets it go)</li>
 * <li>{@code wait <save> <wait ms>}: SaveLockWait.await; prints "got &lt;ms&gt;" (and checks the lock is this process's: a second tryLock is refused) or
 *     "refused &lt;ms&gt;"</li>
 * </ul>
 */
public final class SaveLockWaitJvmTest {
    public static void main(String[] a) throws Exception {
        File save = new File(a[1]);
        if (a[0].equals("hold")) {
            try (SaveStore.Lock l = SaveStore.lock(save)) {
                System.out.println("held");
                System.out.flush();
                Thread.sleep(Long.parseLong(a[2]));
            }
            return;
        }
        long t0 = System.currentTimeMillis();
        SaveStore.Lock l = SaveLockWait.await(save, Long.parseLong(a[2]), 50, null);
        long ms = System.currentTimeMillis() - t0;
        if (l == null) { System.out.println("refused " + ms); return; }
        if (SaveStore.tryLock(save) != null) throw new AssertionError("the lock was taken twice");
        l.close();
        System.out.println("got " + ms);
    }
}
