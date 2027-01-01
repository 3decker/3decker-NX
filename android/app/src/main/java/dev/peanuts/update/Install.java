package dev.peanuts.update;

import android.app.ActivityManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageInfo;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import android.os.Build;
import android.util.Log;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;

import dev.peanuts.InternalBroadcast;
import dev.peanuts.build.BuildPipeline;
import dev.peanuts.build.ModBuildPipeline;

/**
 * A checked update APK to Android's installer (Updates): nothing runs that an install would end, the file is this app's and its signer's (ApkCheck), and the bytes
 * the installer gets are hashed as they are written, so no file changed after its check is ever installed. Android always asks the player.
 */
public final class Install {
    private Install() {}

    private static final String TAG = "nxupdate", ACTION = ".APP_UPDATE_STATUS";

    /** The installer's answers, on the main thread */
    interface Told {
        /** Android wants to ask the player: its screen */
        void ask(Intent confirm);
        void done();
        void failed(Problem p);
    }

    /** Throws why an install would end something now: a game, or a build */
    static void free(Context c) throws Problem {
        String open = dev.nxnative.android.OpenGame.console(c);   // 3DECKER-NX: of any console, also left in the background
        if (open != null) throw new Problem(Problem.Why.GAME_RUNS, open);
        if (BuildPipeline.running() != 0 || ModBuildPipeline.running() != 0 || packing(c)) throw new Problem(Problem.Why.BUILD_RUNS, "");
    }

    /** Whether the packer's process works on something (a foreground service); it may also be there and idle */
    private static boolean packing(Context c) {
        ActivityManager am = c.getSystemService(ActivityManager.class);
        List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l)
            if ((c.getPackageName() + ":pack").equals(p.processName) && p.importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND_SERVICE) return true;
        return false;
    }

    /** Throws why the file may not be installed over this app (reads the file: off the UI thread) */
    static void check(Context c, File apk) throws Problem {
        PackageManager pm = c.getPackageManager();
        PackageInfo own;
        try { own = pm.getPackageInfo(c.getPackageName(), PackageManager.GET_SIGNING_CERTIFICATES); }
        catch (PackageManager.NameNotFoundException e) { throw new Problem(Problem.Why.INSTALLER, e.toString()); }
        PackageInfo got = pm.getPackageArchiveInfo(apk.getPath(), PackageManager.GET_SIGNING_CERTIFICATES);
        ApkCheck.check(facts(got, true), facts(own, false));
    }

    /** history: with the certificates its key was rotated from (an APK's own); the installed app's are only those it is signed with now */
    private static ApkCheck.Facts facts(PackageInfo i, boolean history) {
        if (i == null) return null;
        List<String> certs = new ArrayList<>();
        SigningInfo s = i.signingInfo;
        if (s != null) {
            Signature[] l = history && !s.hasMultipleSigners() ? s.getSigningCertificateHistory() : s.getApkContentsSigners();
            if (l != null) for (Signature x : l) {
                MessageDigest md = ApkDownload.digest();
                md.update(x.toByteArray());
                certs.add(ApkDownload.hex(md));
            }
        }
        return new ApkCheck.Facts(i.packageName, i.getLongVersionCode(), certs);
    }

    /** Sessions an earlier process left (its install was not answered): their copies of the APK go */
    static void abandon(Context c) {
        PackageInstaller pi = c.getPackageManager().getPackageInstaller();
        for (PackageInstaller.SessionInfo s : pi.getMySessions()) {
            try { pi.abandonSession(s.getSessionId()); Log.i(TAG, "install session " + s.getSessionId() + " of an earlier start removed"); }
            catch (RuntimeException e) { Log.w(TAG, "install session " + s.getSessionId() + ": " + e); }
        }
    }

    private static int session;   // the one whose answers count
    private static boolean receiving;
    private static volatile Told teller;   // the last commit's

    /** One APK of a session: its name there, the file and the SHA-256 it must have */
    static final class Part {
        final String name, sha256;
        final File file;
        Part(String name, File file, String sha256) { this.name = name; this.file = file; this.sha256 = sha256; }
    }

    /** 3DECKER-NX: throws when the app is installed in pieces (Pieces): one APK alone in their place would take the consoles out, or bring all of them back */
    public static void whole(Context c) throws Problem {
        if (PieceStore.inPieces(c)) throw new Problem(Problem.Why.PIECES, String.join(", ", PieceStore.pieces(c)));
    }

    /** Hands the file to the installer, which then asks the player (off the UI thread); told gets its answers */
    static void commit(Context c, File apk, String sha256, Told told) throws Problem {
        whole(c);
        commit(c, true, java.util.Collections.singletonList(new Part("base.apk", apk, sha256)), java.util.Collections.emptyList(), told);
    }

    /** 3DECKER-NX: several APKs in one session, all of them or none. full: they are the whole app (the base among them); else they join what is installed, and the splits named in remove go */
    static void commit(Context c, boolean full, List<Part> parts, List<String> remove, Told told) throws Problem {
        Context app = c.getApplicationContext();
        receive(app, told);
        PackageInstaller pi = app.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams sp = new PackageInstaller.SessionParams(full ? PackageInstaller.SessionParams.MODE_FULL_INSTALL : PackageInstaller.SessionParams.MODE_INHERIT_EXISTING);
        sp.setAppPackageName(app.getPackageName());
        long size = 0;
        for (Part p : parts) size += p.file.length();
        long need = size + ApkDownload.MARGIN, free = app.getCacheDir().getUsableSpace();
        if (free < need) throw Problem.space(need, free);   // asked first: with less, Android empties the caches, the download among them, and gives no reason
        sp.setSize(size);
        sp.setInstallReason(PackageManager.INSTALL_REASON_USER);
        if (Build.VERSION.SDK_INT >= 31) sp.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED);   // 3DECKER-NX: Android 12+; before it Android always asks
        // never without the player's yes, whatever installed the app before
        int id = 0;
        try {
            id = pi.createSession(sp);
            try (PackageInstaller.Session s = pi.openSession(id)) {
                for (Part p : parts) {
                    MessageDigest md = ApkDownload.digest();
                    try (InputStream in = new FileInputStream(p.file); OutputStream out = s.openWrite(p.name, 0, p.file.length())) {
                        byte[] b = new byte[1 << 16];
                        for (int k; (k = in.read(b)) > 0; ) { out.write(b, 0, k); md.update(b, 0, k); }
                        s.fsync(out);
                    }
                    String got = ApkDownload.hex(md);
                    if (!got.equals(p.sha256)) throw new Problem(Problem.Why.MISMATCH, p.name + " changed after its check (" + got + ")");
                }
                for (String r : remove) s.removeSplit(r);
                session = id;
                Intent i = new Intent(app.getPackageName() + ACTION).setPackage(app.getPackageName());
                s.commit(PendingIntent.getBroadcast(app, id, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_MUTABLE).getIntentSender());   // mutable: the installer adds its status
            }
        } catch (IOException | RuntimeException e) {
            if (id != 0) try { pi.abandonSession(id); } catch (RuntimeException x) { Log.w(TAG, "install session " + id + ": " + x); }
            if (e instanceof Problem) throw (Problem) e;
            throw e instanceof IOException && ApkDownload.full((IOException) e, 0).why == Problem.Why.NO_SPACE ? ApkCheck.status(PackageInstaller.STATUS_FAILURE_STORAGE, e.toString())
                    : new Problem(Problem.Why.INSTALLER, e.toString());
        }
        Log.i(TAG, "install session " + id + " committed");
    }

    private static synchronized void receive(Context app, Told to) {
        teller = to;
        if (receiving) return;
        receiving = true;
        InternalBroadcast.register(app, new BroadcastReceiver() {
            @Override public void onReceive(Context c, Intent i) {
                Told told = teller;
                int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE), id = i.getIntExtra(PackageInstaller.EXTRA_SESSION_ID, 0);
                if (id != 0 && id != session) return;   // an earlier session's
                if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                    @SuppressWarnings("deprecation")
                    Intent confirm = Build.VERSION.SDK_INT >= 33 ? i.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class) : (Intent) i.getParcelableExtra(Intent.EXTRA_INTENT);
                    if (confirm == null || Build.VERSION.SDK_INT < 33 && !confirmation(c, confirm)) { told.failed(new Problem(Problem.Why.INSTALLER, "no confirmation screen")); return; }
                    told.ask(confirm);
                    return;
                }
                Problem p = ApkCheck.status(st, i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
                if (p == null) told.done(); else told.failed(p);
            }
        }, new IntentFilter(app.getPackageName() + ACTION));
    }

    /** Android 12 (Updater.confirmIntent's rule): the installer's own screen, never one of this app's and with no access to this app's files */
    private static boolean confirmation(Context c, Intent i) {
        String own = c.getPackageName();
        return "android.content.pm.action.CONFIRM_INSTALL".equals(i.getAction()) && !own.equals(i.getPackage()) && (i.getComponent() == null || !own.equals(i.getComponent().getPackageName()))
                && (i.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
                        | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION)) == 0;
    }
}
