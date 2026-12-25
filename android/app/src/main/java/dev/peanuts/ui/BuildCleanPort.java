package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;

import dev.nxnative.android.BuildCleanUi;
import dev.peanuts.PeanutsPrefs;
import dev.peanuts.build.BuildPipeline;
import dev.peanuts.build.NspDirect;
import dev.peanuts.build.Reimport;

import java.io.File;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** 3DECKER-NX (public issue 28): what Clear this build (BuildCleanUi) needs to know of a game of the library: where its builds wrote, and whether its .nup is the app's */
final class BuildCleanPort {
    private BuildCleanPort() {}

    /** Whether the game has something a build made, as far as a quick look says */
    static boolean offered(Activity a, LibraryScanner.Title t) {
        return t.status == LibraryScanner.Status.READY || t.workDir() != null && t.workDir().isDirectory() || BuildPipeline.history(a).last(t.titleId) != null
                || t.base != null && (t.base.canReimport() || t.base.isDirect());
    }

    static void ask(Activity a, String titleId) {
        LibraryScanner.Title t = null;
        for (LibraryScanner.Title x : Library.titlesNow()) if (x.titleId.equalsIgnoreCase(titleId)) t = x;
        if (t == null) return;
        LibraryScanner.Title title = t;
        List<LibraryScanner.Title> all = new ArrayList<>(Library.titlesNow());
        Context app = a.getApplicationContext();
        BuildCleanUi.ask(a, titleId, () -> target(app, title, all), whole -> Library.cleared(a, titleId, whole));
    }

    /** Off the main thread: it reads the .nup's list of contents */
    private static BuildCleanUi.Target target(Context c, LibraryScanner.Title t, List<LibraryScanner.Title> all) {
        BuildCleanUi.Target r = new BuildCleanUi.Target(t.titleId, t.name.isEmpty() ? t.titleId : t.name);
        File base = t.base == null ? null : t.base.file.getAbsoluteFile();
        Set<File> homes = new LinkedHashSet<>(), imports = new LinkedHashSet<>();
        r.buildGames.addAll(PeanutsPrefs.buildGameDirs(c, t.titleId));
        // the names an import gave its file: the game's name, as the build was asked for with it, or the .nup that is there
        for (String d : PeanutsPrefs.gameDirs(c)) imports.add(BuildPipeline.importIn(new File(d), t.name, t.titleId));
        for (File b : r.buildGames) imports.add(new File(b, BuildPipeline.importIn(b, t.name, t.titleId).getName()));
        boolean nup = t.base != null && t.base.canReimport();
        boolean place = nup && imports.contains(base);
        if (nup) imports.add(base);
        if (t.home != null) homes.add(t.home);
        if (base != null && base.getParentFile() != null) homes.add(base.getParentFile());
        for (File i : imports) homes.add(i.getParentFile());
        homes.addAll(r.buildGames);
        r.homes.addAll(homes);
        r.imports.addAll(imports);
        for (File h : homes) r.jobCopies.add(BuildPipeline.jobCopy(c, new File(h, t.titleId + "-work")));
        for (LibraryScanner.Title x : all) {   // every file of every game, but this game's own .nup and direct folder (BuildClean asks for those apart)
            List<LibraryScanner.Source> l = new ArrayList<>(x.originals);
            l.addAll(x.updates); l.addAll(x.dlcs);
            if (x.base != null) l.add(x.base);
            for (LibraryScanner.Source s : l) if (x != t || !s.file.getAbsoluteFile().equals(base) || !nup && !t.base.isDirect()) r.players.add(s.file);
        }
        if (nup) {
            r.nup = base;
            // the import wrote down its size and time; a .nup of an earlier app version: at the import's own place, and written while a build of the game imported
            r.nupMade = PeanutsPrefs.isNupMade(c, base) || place && BuildPipeline.history(c).imported(t.titleId, base.lastModified());
            if (r.nupMade) {
                PeanutsPrefs.nupMade(c, base);   // kept: the history forgets old builds
                List<Reimport.Part> found = new ArrayList<>();
                for (LibraryScanner.Source s : t.originals) found.add(new Reimport.Part(Reimport.BASE, s.titleId, s.version, s.file));
                for (LibraryScanner.Source s : t.updates) if (s.needsImport()) found.add(new Reimport.Part(Reimport.UPDATE, s.titleId, s.version, s.file));
                for (LibraryScanner.Source s : t.dlcs) if (s.needsImport()) found.add(new Reimport.Part(Reimport.DLC, s.titleId, s.version, s.file));
                r.nupAgain = Reimport.canMakeAgain(base, BuildPipeline.nupParts(base), found);
            }
        } else if (t.base != null && t.base.isDirect() && NspDirect.missingFiles(base).isEmpty()) r.direct = base;
        return r;
    }
}
