package dev.peanuts.build;

import android.content.Context;
import android.content.Intent;

import dev.nxnative.android.AppStorage;
import dev.nxnative.android.CpuCores;
import dev.nxnative.android.DumpCheck;
import dev.nxnative.android.DumpLayout;
import dev.nxnative.android.Folders;
import dev.nxnative.android.Game;
import dev.nxnative.android.GameList;
import dev.nxnative.android.Job;
import dev.nxnative.android.Nup;
import dev.nxnative.android.Ondevice;
import dev.nxnative.android.Pack;
import dev.nxnative.android.PackCheck;
import dev.nxnative.android.PackPolicy;
import dev.nxnative.android.PackService;
import dev.nxnative.android.Prefs;
import dev.nxnative.android.Profile;

import java.io.File;
import java.util.List;

/**
 * Upstream's on-device classes (dev.nxnative.android: DumpCheck, Job, AppStorage, PackService, Pack, PackCheck, Folders, Game, Prefs), called directly: a rename
 * there is a compile error here. The build keeps their objects as Object (a DumpCheck.Result, a Job, a Pack), so the accessors below read them. A checked
 * failure of upstream's method (Job.save's IOException, Job.create's JSONException...) comes as a ReflectiveOperationException "&lt;method&gt;: &lt;its
 * exception&gt;", as when these calls were reflective, so the build's handling of it is unchanged.
 */
final class Upstream {
    static final String ACTION_START = "dev.nxnative.android.pack.START", EXTRA_JOB = "job";
    static final int MSG_REGISTER = 1, MSG_UNREGISTER = 2, MSG_STATE = 3, MSG_PERCENT = 9;

    private Upstream() {}

    /** A checked failure of upstream's method, as the reflective call reported it */
    private static ReflectiveOperationException failed(String name, Exception c) { return new ReflectiveOperationException(name + ": " + c, c); }

    /** The packages of a .nup (Nup.open(f).packages), empty when it cannot be read */
    static List<Reimport.Part> nupParts(File nup) {
        List<Reimport.Part> out = new java.util.ArrayList<>();
        try {
            for (Nup.Pkg p : Nup.open(nup).packages)
                out.add(new Reimport.Part(p.kind, String.format(java.util.Locale.ROOT, "%016X", p.titleId), p.version, null));
        } catch (java.io.IOException | RuntimeException e) { android.util.Log.w("peanuts", "nup " + nup + ": " + e); out.clear(); }
        return out;
    }

    static String str(Object o) { return o == null ? "" : o.toString(); }

    // ---- DumpCheck ----

    /** DumpCheck.check(dump, needFree, anyBuild): the Result object (fields dump, work, titleId, error, version, otherBuild, untested, detail) */
    static Object dumpCheck(File dump, boolean needFree, boolean anyBuild) {
        return DumpCheck.check(dump, needFree, anyBuild);
    }

    // 3DECKER-NX begin: an update or DLC in a file of its own beside the game (Nup.companions)
    /** The same for one version, when the dump has it (DumpLayout.find's only) */
    static Object dumpCheck(File dump, boolean needFree, boolean anyBuild, long only) { return DumpCheck.check(dump, needFree, anyBuild, only); }
    static boolean versionBeside(File dump, long version) { return DumpLayout.beside(dump, version); }
    static long packPlays(Object pack, File dump) { return DumpLayout.played((Pack) pack, dump); }
    static boolean packMoves(Object pack, File dump, long version) { return DumpLayout.moves((Pack) pack, dump, version); }
    static java.util.Collection<String> addonsBeside(Object pack, File dump) { return DumpLayout.addonsBeside((Pack) pack, dump).values(); }
    static void jobWithout(Object job, java.util.Collection<String> ids) throws ReflectiveOperationException {
        try { ((Job) job).without(ids); } catch (org.json.JSONException e) { throw failed("without", e); }
    }
    // 3DECKER-NX end

    // A DumpCheck.Result's fields
    static String resultError(Object r) { return ((DumpCheck.Result) r).error; }
    static boolean resultOtherBuild(Object r) { return ((DumpCheck.Result) r).otherBuild; }
    static String resultDetail(Object r) { return str(((DumpCheck.Result) r).detail); }
    static String resultTitleId(Object r) { return str(((DumpCheck.Result) r).titleId); }
    static File resultDump(Object r) { return ((DumpCheck.Result) r).dump; }
    static long resultVersion(Object r) { return ((DumpCheck.Result) r).version; }

    /** Points a freshly made DumpCheck.Result's work folder at the variant's own (ModdedBuild/Prepare.runModded) before Job.create reads it, instead of
     *  DumpCheck's own fixed &lt;dump&gt;/../&lt;id&gt;-work convention, so the modded job never shares (and so never fights over) the normal job's job.json */
    static void resultWork(Object r, File work) { ((DumpCheck.Result) r).work = work; }

    /**
     * The application of a collection's game (titleId is program n &gt; 0 of it, with a profile, and its program 0 has none: Kingdom Hearts HD 1.5+2.5 ReMIX's
     * games), null for every other title. The import takes the application from the files, the one .nup of all its games. A Switch 1 application's only
     * (01...): a Switch 2 Edition's program 1 is 04... beside its 01... application (Profile.otherPrograms), whose ID this cannot make from its own
     */
    static String collectionApp(String titleId) {
        if (titleId == null || !titleId.matches("01[0-9A-Fa-f]{14}")) return null;
        long t = Long.parseUnsignedLong(titleId, 16);
        if ((t & 0xF) == 0) return null;
        String app = String.format(java.util.Locale.ROOT, "%016X", t & ~0xFL);
        try {
            return Profile.of(titleId.toUpperCase(java.util.Locale.ROOT)) != null && Profile.of(app) == null ? app : null;
        } catch (RuntimeException e) { return null; }
    }

    /** Pack.nupMembers(nup): the games of a collection's .nup, empty for every other file */
    static List<String> collectionGames(File nup) {
        List<String> out = new java.util.ArrayList<>();
        try { for (Object id : Pack.nupMembers(nup)) out.add(String.valueOf(id)); }
        catch (RuntimeException e) { android.util.Log.w("peanuts", "collection " + nup + ": " + e); }
        return out;
    }

    /** DumpCheck.checkProgram(dump, n, needFree): program n &gt; 0 of a .nup as a job's game, the same Result as dumpCheck */
    static Object dumpCheckProgram(File dump, int n, boolean needFree) {
        return DumpCheck.checkProgram(dump, n, needFree);
    }

    /**
     * The program of a collection's .nup that titleId is (Pack.nupMembers: a game of Kingdom Hearts HD 1.5+2.5 ReMIX, whose menu, program 0, has no profile),
     * 0 for every other game and card
     */
    static int collectionProgram(File dump, String titleId) {
        if (dump == null || titleId == null || !titleId.matches("[0-9A-Fa-f]{16}")) return 0;
        for (String id : collectionGames(dump)) if (titleId.equalsIgnoreCase(id)) return (int) (Long.parseUnsignedLong(titleId, 16) & 0xF);
        return 0;
    }

    static File workOf(File dump, String titleId) {
        return DumpCheck.workOf(dump, titleId);
    }

    /** Profile.of(titleId).shaderTotal: the shaders Prepare translates for this app's profile of the game (the build's percent plans with it), 0 when unknown */
    static int shaderTotal(String titleId) {
        try {
            Profile p = Profile.of(titleId);
            return p == null ? 0 : p.shaderTotal;
        } catch (RuntimeException e) {
            return 0;
        }
    }

    /** 3DECKER-NX: Profile.supportedList: the versions of the game this app supports ("1.0.0 / 1.2.1"), "" when it names none */
    static String supportedVersions(String titleId) {
        Profile p = titleId == null ? null : Profile.of(titleId.toUpperCase(java.util.Locale.ROOT));
        return p == null ? "" : p.supportedList();
    }

    /** Profile.otherPrograms(titleId): the title IDs of the other programs of the game this app has profiles for (SONIC X SHADOW GENERATIONS' program 1), "" for none */
    static String otherPrograms(String titleId) {
        try {
            StringBuilder s = new StringBuilder();
            for (Profile p : Profile.otherPrograms(titleId)) s.append(s.length() == 0 ? "" : ", ").append(str(p.titleId));
            return s.toString();
        } catch (RuntimeException e) {
            return "";
        }
    }

    /** DumpLayout.findFor(the game's pack, dump, anyBuild): its modules' build IDs (module → NSO build ID), null when it found none; why goes to why[0] */
    static java.util.Map<String, String> dumpBuildIds(Context c, String titleId, File dump, boolean anyBuild, String[] why) {
        File dir = DumpLayout.hasBeside(dump) ? packFor(c, dump, titleId) : null;   // 3DECKER-NX: the version the pack plays, not an update beside the game it was not made with
        DumpLayout.Found f = DumpLayout.findFor(dir == null ? null : (Pack) packRead(dir), dump, anyBuild);
        why[0] = f.error;
        return f.buildIds;
    }

    // ---- Pack / titles ----

    /** Pack.titleIdOf(game): a .nup's or a dump folder's base title id */
    static String titleIdOf(File game) throws ReflectiveOperationException {
        try { return str(Pack.titleIdOf(game)); } catch (java.io.IOException e) { throw failed("titleIdOf", e); }
    }

    /** Pack.read(dir), or null when it does not read */
    static Object packRead(File dir) {
        try { return Pack.read(dir); } catch (java.io.IOException | RuntimeException e) { return null; }
    }

    // A Pack's fields
    static boolean packSimulated(Object pack) { return ((Pack) pack).simulated; }
    static String packTitleId(Object pack) { return str(((Pack) pack).titleId); }
    static String packMadeBy(Object pack) { return ((Pack) pack).madeBy(); }   // 3DECKER-NX
    static String packName(Object pack) { return str(((Pack) pack).name); }
    static List<String> packBuilds(Object pack) { return ((Pack) pack).builds; }
    static boolean packFromDumpTables(File pack, String titleId) { return Pack.fromDumpTables(pack, titleId); }   // 3DECKER-NX
    static boolean packHasAddon(File pack, int index) throws java.io.IOException { return Pack.madeWithAddon(pack, index); }   // 3DECKER-NX
    static boolean packHasAddons(File pack) throws java.io.IOException { return Pack.hasAddons(pack); }   // 3DECKER-NX

    static File appPack(Context c, String titleId) {
        return AppStorage.pack(c, titleId);
    }

    static File packFor(Context c, File game, String titleId) {
        return Folders.packFor(c, game, titleId);
    }

    /** PackCheck.blocking(c, pack, dump): why the pack's code cannot run with this dump, null when it fits */
    static String packBlocking(Context c, Object pack, File dump) {
        return PackCheck.blocking(c, (Pack) pack, dump);
    }

    /** 3DECKER-NX: PackCheck.remake(c, pack, dump): why the pack's code is to be made again for this dump, null when a build would give the same */
    static String packRemake(Context c, Object pack, File dump) {
        return PackCheck.remake(c, (Pack) pack, dump);
    }

    /** PackCheck.code(c, pack, dump): TRUE when the pack's rewritten code is this APK's rewriter's (its tools, the profile's patches.py and build rows), FALSE when it
     *  is out of date, null when it cannot be judged */
    static Boolean packCode(Context c, Object pack, File dump) {
        return PackCheck.code(c, (Pack) pack, dump);
    }

    /** PackCheck.shaders(packDir, titleId): the shader library's problem, null when current */
    static String packShaders(File packDir, String titleId) {
        return PackCheck.shaders(packDir, titleId);
    }

    /** PackPolicy.reason(battery %, charging, thermal status, the reason it was paused for, heat override, ms hot): why the packer pauses now, null to run */
    static String packPolicyReason(int batteryPct, boolean charging, int thermal, String was, boolean heatOverride, long hotMs) {
        return PackPolicy.reason(batteryPct, charging, thermal, was, heatOverride, hotMs);
    }

    /** PackPolicy.canOverride(reason, thermal): whether Go on anyway may lift the pause */
    static boolean packPolicyCanOverride(String reason, int thermal) { return PackPolicy.canOverride(reason, thermal); }

    // ---- Job ----

    static File jobFileOf(File work) {
        return Job.fileOf(work);
    }

    static Object jobRead(File f) throws ReflectiveOperationException {
        try { return Job.read(f); } catch (java.io.IOException e) { throw failed("read", e); }
    }

    static Object jobCreate(Object dumpResult, File appPack) throws ReflectiveOperationException {
        try { return Job.create((DumpCheck.Result) dumpResult, appPack); } catch (org.json.JSONException e) { throw failed("create", e); }
    }

    /** A job of program n &gt; 0 (Job.program, as Job.createProgram marks one): its steps run on program/&lt;n&gt;/ with pack_android.py --program n */
    static void jobProgram(Object job, int n) throws ReflectiveOperationException {
        try { jobJson(job).put("program", n); } catch (org.json.JSONException e) { throw new ReflectiveOperationException("program", e); }
    }

    /** The job's JSON (job.json as this run holds it) */
    static org.json.JSONObject jobJson(Object job) { return ((Job) job).o; }

    static Object jobAdopt(Object dumpResult, File packDir, boolean code, boolean shaders) throws ReflectiveOperationException {
        try { return Job.adopt((DumpCheck.Result) dumpResult, packDir, code, shaders); } catch (org.json.JSONException e) { throw failed("adopt", e); }
    }

    static void jobSave(Object job) throws ReflectiveOperationException {
        try { ((Job) job).save(); } catch (java.io.IOException e) { throw failed("save", e); }
    }

    /** Job.tryAnyway(on): the job goes on with its checks relaxed (an untested game version, shaders the profile does not list) */
    static void jobTryAnyway(Object job, boolean on) { ((Job) job).tryAnyway(on); }

    static boolean jobTryAnyway(Object job) { return ((Job) job).tryAnyway(); }

    /** Job.modArgs(joinedArgv): a modded variant job's extra rewrite-step argv, one token per line (dev.peanuts.build.ModdedBuild.rewriteArgv) */
    static void jobModArgs(Object job, String joinedArgv) throws ReflectiveOperationException {
        try { ((Job) job).modArgs(joinedArgv); } catch (org.json.JSONException e) { throw failed("modArgs", e); }
    }

    /** Job.modArgs(): the job's extra rewrite-step argv, "" for none */
    static String jobModArgs(Object job) { return str(((Job) job).modArgs()); }

    /** Job.reuseShaders(normalPackShaders): skips split/shaders on a modded variant job and points its shader cache at the normal pack's own library */
    static void jobReuseShaders(Object job, File normalPackShaders) throws ReflectiveOperationException {
        try { ((Job) job).reuseShaders(normalPackShaders); } catch (org.json.JSONException e) { throw failed("reuseShaders", e); }
    }

    // ---- Prefs: the game's own env lines (its Game settings) ----

    static String gameEnv(Context c, String titleId) {
        return str(Prefs.gameEnv(c, titleId));
    }

    static void gameEnv(Context c, String titleId, String text) {
        Prefs.gameEnv(c, titleId, text);
    }

    /** Job.fix(): what a failed job's card offers (PrepareText.FIX_*: "retry", "anyway", "none", "update") */
    static String jobFix(Object job) { return str(((Job) job).fix()); }

    /** Job.remembered: the job file Home's Prepare card follows, null when none */
    static File jobRemembered(Context c) {
        return Job.remembered(c);
    }

    static String jobTitle(Object job) { return str(((Job) job).titleId()); }
    static long jobUpdated(Object job) { return ((Job) job).updated(); }

    static void jobRemember(Context c, File jobFile) {
        Job.remember(c, jobFile);
    }

    static File jobFile(Object job) { return ((Job) job).file; }

    /**
     * Ondevice.Panel.programDue(dumpResult, c): the first program n &gt; 0 of a .nup game that this app has a profile for and that has no build in the app's packs/
     * nor beside the game, as a saved job; its job file, null when every such program has a build (or the game is not a .nup)
     */
    static File programDue(Context c, Object dumpResult) {
        Job j = Ondevice.Panel.programDue((DumpCheck.Result) dumpResult, c);
        return j == null ? null : jobFile(j);
    }
    static String jobState(Object job) { return str(((Job) job).state()); }
    /** Job.state(state, reason, error): a new state of the job (saved by jobSave) */
    static void jobMemLevelUp(Object job) { ((Job) job).memLevelUp(); }

    static void jobState(Object job, String state, String reason, String error) { ((Job) job).state(state, reason, error); }
    static String jobReason(Object job) { return str(((Job) job).reason()); }
    static String jobName(Object job) { return str(((Job) job).name()); }
    static File jobDump(Object job) { return ((Job) job).dump(); }
    static File jobPack(Object job) { return ((Job) job).pack(); }
    static long jobVersion(Object job) { return ((Job) job).version(); }
    static long jobCreated(Object job) { return ((Job) job).created(); }

    /** The intent Ondevice's panel sends to run a job: PackService ACTION_START with the job file (the ":pack" process) */
    static Intent packStart(Context c, File jobFile) {
        return new Intent(c, PackService.class).setAction(ACTION_START).putExtra(EXTRA_JOB, jobFile.getPath());
    }

    static Intent packBind(Context c) { return new Intent(c, PackService.class); }

    /** The packer's Go on anyway (PackService.ACTION_GO_ON, EXTRA_FROM): its heat pause is lifted while it runs the job; from the build card (#803) */
    static Intent packGoOn(Context c) {
        return new Intent(c, PackService.class).setAction("dev.nxnative.android.pack.GO_ON").putExtra("from", "card");
    }

    /** The packer's Pause (PackService.ACTION_PAUSE, EXTRA_FROM: who asked, for its log) */
    static Intent packPause(Context c, String from) {
        return new Intent(c, PackService.class).setAction(PackService.ACTION_PAUSE).putExtra(PackService.EXTRA_FROM, from);
    }

    // ---- The game list (Ondevice.Panel.addGame, once a job is done) ----

    /** Whether the launcher's list has a game with this dump and pack */
    static boolean listed(Context c, File dump, File pack) {
        for (Game g : Game.load(c)) {
            if (samePath(str(g.gameDir), dump.getPath()) && samePath(str(g.packDir), pack.getPath())) return true;
        }
        return false;
    }

    /** 3DECKER-NX: a job the player starts again, its game removed from the list since: its end adds it again (FinishedJobs) */
    static void again(Context c, Object job) { if (!listed(c, jobDump(job), jobPack(job))) dev.nxnative.android.FinishedJobs.again(c, jobFile(job), jobCreated(job)); }

    /** The launcher's list rows of one title: {name, gameDir, packDir} each (Share build log finds the game's work folders from them) */
    static List<String[]> listedGames(Context c, String titleId) {
        List<String[]> out = new java.util.ArrayList<>();
        for (Game g : Game.load(c))
            if (titleId.equalsIgnoreCase(str(g.titleId))) out.add(new String[] {str(g.name), str(g.gameDir), str(g.packDir)});
        return out;
    }

    /** Prefs.buildTag(c): the build tag Home's header and every log's first line show */
    static String buildTag(Context c) {
        try { return str(Prefs.buildTag(c)); } catch (RuntimeException e) { return "?"; }
    }

    /** CpuCores.shaderWorkers(): the packer's worker count by cores (an APK without the on-device packer: 4) */
    static int cpuWorkers() {
        try { return CpuCores.shaderWorkers(); } catch (RuntimeException e) { return 4; }
    }

    static boolean samePath(String a, String b) {
        try {
            return GameList.samePath(a, b);
        } catch (RuntimeException e) {
            return a != null && a.equals(b);
        }
    }

    /**
     * Ondevice.Panel.addGame without the panel: the finished job's game into the list with its pack (Game.put), the job marked added ("added" in the ondevice prefs,
     * so the panel does not add it again), a picked pack folder moved to the new pack (Folders.pickedPack). A simulated pack (the fake engine) is not listed.
     * Returns the game's name, or null when nothing was added.
     */
    static String addGame(Context c, Object job) {
        File jf = jobFile(job);
        dev.nxnative.android.FinishedJobs.mark(c, jf, jobCreated(job));
        File dump = jobDump(job), pack = jobPack(job);
        if (listed(c, dump, pack)) return jobName(job);
        Object p = packRead(pack);
        if (p == null) return null;
        if (packSimulated(p)) return null;
        String name = packName(p);
        if (name.isEmpty()) name = jobName(job);
        String titleId = packTitleId(p);
        if (titleId.isEmpty()) titleId = jobTitle(job);
        Game.put(c, new Game(titleId, name, dump.getPath(), pack.getPath()));
        try {
            String picked = Folders.pickedPack(c, titleId);
            if (picked != null && !picked.equals(pack.getPath())) Folders.pickedPack(c, titleId, pack.getPath());
        } catch (RuntimeException e) {
            // the picked pack folder is a convenience; the game is listed
        }
        return name;
    }

    /** Prefs.open(c, name): MODE_MULTI_PROCESS, shared with the ":pack" process */
    static android.content.SharedPreferences prefs(Context c, String name) {
        try {
            return Prefs.open(c, name);
        } catch (RuntimeException e) {
            return c.getSharedPreferences(name, Context.MODE_MULTI_PROCESS);
        }
    }
}
