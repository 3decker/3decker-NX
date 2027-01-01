package dev.peanuts.update;

import java.util.function.Predicate;

/** A release newer than this app, as upstream's updater picked it (Updater.offer): its version, its notes, its APK, and the hosts its source allows for it */
public final class Offer {
    public final String tag, version, notes, sourceName, page;
    /** A pre-release: offered with Settings › App › Beta updates on only */
    public final boolean beta;
    public final ApkDownload.Want apk;
    final Predicate<String> apkHost;
    /** 3DECKER-NX: the release's small updates to this APK, each from one earlier APK (SmallUpdate.pick) */
    public final java.util.List<ApkDownload.Want> patches;

    /** The release's consoles as APKs of their own, and the small updates to them (PieceList); empty when it has none */
    public java.util.List<ApkDownload.Want> pieces = java.util.Collections.emptyList();

    /** GitHub's own storage, where github.com sends a release's file today; only for the APK, never for a picture of the notes */
    static final String GITHUB_FILES = "https://release-assets.githubusercontent.com/";

    /** page: the source's releases in a browser (null: none). apkHost: whether an address is on a host the source allows for its files */
    public Offer(String tag, String version, String notes, String name, String url, long size, String sha256, String sourceName, String page,
                 boolean beta, Predicate<String> apkHost) { this(tag, version, notes, name, url, size, sha256, sourceName, page, beta, apkHost, java.util.Collections.emptyList()); }

    public Offer(String tag, String version, String notes, String name, String url, long size, String sha256, String sourceName, String page,
                 boolean beta, Predicate<String> apkHost, java.util.List<ApkDownload.Want> patches) {
        this.patches = patches;
        this.tag = tag; this.version = version; this.notes = notes; this.sourceName = sourceName; this.page = page; this.beta = beta;
        this.apk = new ApkDownload.Want(tag, name, url, size, sha256);
        this.apkHost = "GitHub".equals(sourceName) ? apkHost.or(u -> u.startsWith(GITHUB_FILES)) : apkHost;
    }
}
