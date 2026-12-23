package dev.nxnative.android;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;

/**
 * 3DECKER-NX: a question from the developer about one of this phone's reports, as an Android notification. A job every 6 hours (only while the phone
 * keeps reports that can be asked about, FollowUp's list) asks the Worker as the app's start does; a new question posts one notification, once. Tapping it
 * opens the app, which shows the question's popup at once (FollowUp.fromNotification). Only the reports' numbers and keys go to the Worker, as at the start.
 */
public final class FollowUpJob extends JobService {
    static final int JOB = 0x33666f01;
    static final String CHANNEL = "followup";
    private static final long EVERY_MS = 6L * 3600_000L;

    /** After a report was sent and at each app start: the periodic check, while there is something to ask about; a pending check keeps its time */
    static void schedule(Context c) {
        JobScheduler js = c.getSystemService(JobScheduler.class);
        if (js == null) return;
        if (!FollowUp.hasReports(c)) { js.cancel(JOB); return; }
        if (js.getPendingJob(JOB) != null) return;
        js.schedule(new JobInfo.Builder(JOB, new ComponentName(c, FollowUpJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(EVERY_MS).setPersisted(false).build());
    }

    @Override public boolean onStartJob(JobParameters p) {
        Context app = getApplicationContext();
        new Thread(() -> {
            try {
                if (!canTell(app)) return;   // notifications are off: the question waits, not marked as told (the app's start shows it, or this once they are on)
                FollowUp.Ask q = FollowUp.newQuestion(app);
                if (q != null) { notify(app, q); FollowUp.told(app, q); }
            } finally { jobFinished(p, false); }
        }, "followup-job").start();
        return true;
    }

    @Override public boolean onStopJob(JobParameters p) { return true; }

    /** Whether a notification would show: Android 13's permission, the app's notifications and this channel's, which the player can turn off */
    private static boolean canTell(Context c) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null || !nm.areNotificationsEnabled()) return false;
        NotificationChannel ch = nm.getNotificationChannel(CHANNEL);
        return ch == null || ch.getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    /** One notification for the question (its id the report's number, so a later question on the same report replaces it) */
    static void notify(Context c, FollowUp.Ask q) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null) return;
        NotificationChannel ch = new NotificationChannel(CHANNEL, dev.peanuts.ui.Lang.any(c, "Questions about your reports"), NotificationManager.IMPORTANCE_DEFAULT);
        ch.setDescription(dev.peanuts.ui.Lang.any(c, "When the developer asks something about a report you sent"));
        nm.createNotificationChannel(ch);   // no change when it exists (the player's own settings for it are kept)
        Intent open = new Intent(c, MainActivity.class).putExtra(FollowUp.EXTRA, q.n).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(c, Integer.parseInt(q.n), open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        String text = q.text.length() > 200 ? q.text.substring(0, 200) + "…" : q.text;
        Notification n = new Notification.Builder(c, CHANNEL).setSmallIcon(android.R.drawable.stat_notify_chat)
                .setContentTitle(dev.peanuts.ui.Lang.any(c, q.answer ? "The developer answered your question #{}" : "The developer has a question about your report #{}").replace("{}", q.n))
                .setContentText(text).setStyle(new Notification.BigTextStyle().bigText(text))
                .setContentIntent(pi).setAutoCancel(true).build();
        nm.notify(CHANNEL, Integer.parseInt(q.n), n);
    }

    /** The question's popup showed or was answered: its notification goes */
    static void cancel(Context c, String n) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        try { if (nm != null) nm.cancel(CHANNEL, Integer.parseInt(n)); } catch (NumberFormatException e) { /* not a report number */ }
    }
}
