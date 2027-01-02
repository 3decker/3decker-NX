package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.RadioButton;
import android.widget.TextView;

import dev.nxnative.android.BananaBackgroundView;
import dev.nxnative.android.GpuDriver;
import dev.nxnative.android.R;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeSet;

import javax.net.ssl.HttpsURLConnection;

/**
 * Settings › GPU driver (MainActivity's row, and the Readiness check's "Pick a GPU driver"), in place of upstream's three list dialogs. One page:
 * the drivers on the phone (System and each installed one, a row to pick, Remove beside a custom one) and the ways to add one (a download source,
 * a zip in the app's folder, a zip picked anywhere). A source opens its own page: its GitHub releases, newest first, each with its date, its notes
 * (GitHubText) and its files; a file says which Adreno it is made for (DriverMatch) and installs with one tap: downloaded with its progress,
 * unpacked by upstream's GpuDriver.install (DriverPort) and picked. Nothing goes to the network before a source is opened. Back closes a source,
 * then the page; Settings' row shows the pick when it is in front again.
 */
public final class DriverActivity extends Activity {
    public static final int REQUEST_GAME = 8;
    private static final int REQ_ZIP = 1;
    private static final long MAX_ZIP = 512L << 20;   // as upstream's DriverFetch: no driver package is larger
    private static final long CACHE_MS = 10 * 60_000;
    private static final int SHOWN = 8;
    private static final String TAG = dev.peanuts.LogTags.PEANUTS;

    /** What a source is, in a sentence; a source upstream adds later shows its address only */
    private static final Map<String, String> ABOUT = new HashMap<>();
    static {
        ABOUT.put(OwnDriver.REPO, OwnDriver.ABOUT);   // 3DECKER-NX
        ABOUT.put("MrPurple666/purple-turnip", "Turnip, the open Mesa driver, in one build for Adreno 6xx, 7xx and 8xx.");
        ABOUT.put("K11MCH1/AdrenoToolsDrivers", "Turnip builds, and Qualcomm's own drivers taken from other devices.");
        ABOUT.put("whitebelyash/freedreno_turnip-CI", "Turnip test builds aimed at Adreno 8xx. Its author calls them unstable.");
        ABOUT.put("Weab-chan/freedreno_turnip-CI", "Turnip built from Mesa every two weeks, with builds for some phones' quirks.");
        ABOUT.put("crueter/GameHub-8Elite-Drivers", "Qualcomm's drivers from GameHub, for Adreno 8xx (Snapdragon 8 Elite).");
        ABOUT.put("StevenMXZ/Adreno-Tools-Drivers", "Turnip builds and Qualcomm's own drivers, most of them for Adreno 8xx.");
        ABOUT.put("Alliance-Sky/turnip-peanuts-native", "Turnip tuned for Switch 1 games: one zip for Adreno 6xx and 7xx, one for Adreno 8xx. Keeps the GPU clock floor working without root.");
        ABOUT.put("seph1709/turnip-a6xx-ubwc", "Turnip for Adreno 6xx only that keeps images compressed (UBWC): about 10 to 15% faster on those GPUs.");
        ABOUT.put("Balemuni/Balemunis-Aurora", "Turnip builds for Adreno, including an edition tuned for Snapdragon 8 Gen 2.");
        ABOUT.put("JimVulkan/mali-panvk", "Mesa PanVK builds for supported Mali and Immortalis GPUs with Arm's kbase kernel driver.");
        ABOUT.put("JimVulkan/radv-xclipse", "RADV, the open Mesa driver for AMD GPUs, for Samsung Xclipse with Android 14 or newer. To test: this app has not tried it.");   // 3DECKER-NX
        ABOUT.put("faux123/panvk-faux123-driver-rp4pro", "PanVK builds for Mali-G57, G77, G610 and G710; from v1.1.4 games also draw right on the Immortalis-G925 (older builds leave stray marks there). From v1.1.5 with placed memory maps on G57 and G77.");
    }

    static final class Asset {
        final String name, url; final long size; TreeSet<String> gpus = new TreeSet<>();
        String sha256;   // 3DECKER-NX: GitHub's digest of the asset (sha256:…, on assets uploaded since 2025): the download must match it; null when it has none
        Asset(String name, String url, long size) { this.name = name; this.url = url; this.size = size; }
    }

    static final class Release {
        final String title, date, notes; final boolean prerelease; final List<Asset> assets = new ArrayList<>();
        Release(String title, String date, String notes, boolean prerelease) { this.title = title; this.date = date; this.notes = notes; this.prerelease = prerelease; }
    }

    /** A source's releases as last read (this process): kept a few minutes, so going back and forth reads GitHub once */
    private static final class Read { final long at = System.currentTimeMillis(); List<Release> releases; String error; }
    private static final Map<String, Read> READ = new HashMap<>();
    // Both entry points and recreated pages share the same main-thread install guard.
    private static boolean installing;
    private static DriverActivity visiblePage;

    /** A file being installed or done: its progress, then its result */
    private static final class Job { final String url; volatile long done, total; boolean finished; String result; boolean failed; Job(String url) { this.url = url; } }

    private final Handler ui = new Handler(Looper.getMainLooper());
    private LinearLayout content;
    private String gameTitleId, gameName;   // null title ID means the app-wide driver
    private String console;   // 3DECKER-NX: another console's pick from the same drivers (ConsoleDrivers: "s2", "gc", "wiiu", "n3ds"); null for Switch 1
    private String[] source;   // { owner/name, label } while a source's page shows
    private int shown = SHOWN;
    private Job job;   // one install at a time
    private ProgressBar jobBar;
    private TextView jobText;
    private String fileResult;   // the last install from a file, on the main page
    private boolean fileFailed;
    private String focusSource;   // the source row to focus when its page closes
    private final java.util.Set<String> openNotes = new java.util.HashSet<>();   // the releases whose notes are open (source, title)

    public static void open(Activity a) { a.startActivity(new Intent(a, DriverActivity.class)); }

    /** 3DECKER-NX: the page for the driver a notice names (ApkFit.driverNeed): a PanVK one's own downloads at once, the page with its advice first for the rest. Back leads to the page.
     *  game: the title ID of a game with a pick of its own, whose page it is then; null for the driver of all games */
    public static void openNeeded(Activity a, String need, String game) {
        DriverAdvice.Advice ad = DriverAdvice.needed(need);
        Intent i = new Intent(a, DriverActivity.class);
        if (game != null) i.putExtra("title_id", game).putExtra("game_name", dev.nxnative.android.CheatsBridge.name(game));
        if (ad != null) {
            boolean here = false;   // one that is installed is picked on the page (Use), not downloaded again
            try { for (DriverPort.Driver d : DriverPort.installed(a)) here |= DriverAdvice.fits(ad, d.name); } catch (RuntimeException e) { Log.w(TAG, "gpu drivers: " + e); }
            if (!here) i.putExtra("source", ad.repo);
        }
        a.startActivity(i);
    }

    public static void openForGame(Activity a, String titleId, String gameName) {
        Intent intent = new Intent(a, DriverActivity.class).putExtra("title_id", titleId).putExtra("game_name", gameName);
        a.startActivityForResult(intent, REQUEST_GAME);
    }

    /** 3DECKER-NX: the same page for another console's driver (Switch 2, GameCube / Wii, Wii U, 3DS), from the one set of drivers */
    public static void openForConsole(Activity a, String console) { a.startActivity(new Intent(a, DriverActivity.class).putExtra("console", console)); }

    /** 3DECKER-NX: every startActivity comes through here: the season's icon waits while another app's page is open (Seasonal) */
    @Override public void startActivityForResult(Intent i, int request, android.os.Bundle options) {
        super.startActivityForResult(i, request, options);
        dev.peanuts.ui.Seasonal.started(this, i);
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        console = getIntent().getStringExtra("console");
        gameTitleId = getIntent().getStringExtra("title_id");
        gameName = getIntent().getStringExtra("game_name");
        String from = saved == null ? getIntent().getStringExtra("source") : null;   // openNeeded; a turned page is the main one again, as with a source picked by hand
        if (from != null) for (String[] s : DriverPort.sources()) if (s[0].equals(from)) source = s;
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, R.color.bn_bg));
        frame.addView(new BananaBackgroundView(this), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(frame);
        content = PUi.page(this, frame, 760);
        ((View) content.getParent()).setFocusable(false);   // past a long text the page scrolls on; as the focus itself it would grey out whole
        try {   // a controller: Settings' focus frame (PadFocus.watch)
            dev.nxnative.android.PadFocus.watch(getWindow());
        } catch (RuntimeException e) { Log.w(TAG, "focus frame: " + e); }
    }

    @Override protected void onStart() {
        super.onStart();
        visiblePage = this;
        render();
    }

    @Override protected void onStop() {
        if (visiblePage == this) visiblePage = null;
        super.onStop();
    }

    private static void installFinished() {
        installing = false;
        if (visiblePage != null && !visiblePage.isFinishing()) visiblePage.render();
    }

    @Override public void onBackPressed() {
        if (source != null) { closeSource(); return; }
        super.onBackPressed();
    }

    @Override public boolean onKeyUp(int keyCode, android.view.KeyEvent e) {
        if (keyCode == android.view.KeyEvent.KEYCODE_BUTTON_B) { onBackPressed(); return true; }   // B is Back, as on Settings
        return super.onKeyUp(keyCode, e);
    }

    private void render() {
        content.removeAllViews();
        jobBar = null; jobText = null;
        if (source == null) main(); else sourcePage();
    }

    // ---- The main page ----

    private void main() {
        if (console != null) { consoleMain(); return; }
        content.addView(PUi.header(this, PUi.back(this, v -> finish()), "GPU driver", gameName, null));
        PUi.add(content, PUi.body(this, "System is the phone's own driver. A custom one can make a game run faster or look right, and another game worse. "
                + (gameTitleId != null ? "Your choice applies to this game on its next start." : "Your choice applies to games using the app default.")), 4);

        List<DriverPort.Driver> drivers = new ArrayList<>();
        String chosen = null;
        String defaultTitle = "Default (System)";
        try {
            drivers = DriverPort.installed(this);
            File appDriver = DriverPort.selected(this);
            String appChoice = appDriver == null ? null : appDriver.getName();
            if (gameTitleId == null) {
                chosen = appChoice;
            } else {
                chosen = DriverPort.gameChoice(this, gameTitleId);
                String recommended = DriverPort.gameRecommendation(this, gameTitleId);
                defaultTitle = recommended == null ? "Default (" + driverName(drivers, appChoice) + ")"
                        : "Recommended (" + driverName(drivers, recommended) + ")";
            }
        }
        catch (RuntimeException e) { Log.w(TAG, "gpu drivers: " + e); }
        String gpu = DriverPort.gpu();

        recommended(drivers, chosen, gameTitleId != null && chosen == null);

        PUi.add(content, PUi.section(this, "On this phone"), PUi.SECTION_GAP);
        LinearLayout list = PUi.add(content, PUi.listCard(this), 8);
        boolean useDefault = gameTitleId != null && chosen == null;
        if (gameTitleId != null)
            list.addView(choice(defaultTitle, "Follow the recommendation for this game or the app default.", useDefault, null, true));
        boolean useSystem = !useDefault && pickedDriver(drivers, chosen) == null;
        list.addView(choice("System", gpu != null ? "The phone's own driver for its " + gpu + "." : "The phone's own driver.", useSystem, null, false));
        for (DriverPort.Driver d : drivers) list.addView(choice(d.name, withProblem(about(d), problem(d)), d.dir.getName().equals(chosen), d, false));

        if (gameTitleId == null) otherConsoles(drivers);
        addDriver(gpu);
    }

    /**
     * 3DECKER-NX: Switch 2, GameCube / Wii, Wii U and 3DS pick from the same drivers (ConsoleDrivers), each its own: a row each under Switch's list, with
     * what it uses, opening its own page
     */
    private void otherConsoles(List<DriverPort.Driver> drivers) {
        List<String> all = DriverPort.consoles();
        if (all.isEmpty()) return;
        PUi.add(content, PUi.section(this, "Other consoles"), PUi.SECTION_GAP);
        LinearLayout list = PUi.add(content, PUi.listCard(this), 8);
        for (String k : all) {
            String label = k, now;
            try {
                label = DriverPort.consoleLabel(k);
                now = consoleChoiceText(k, DriverPort.consolePick(this, k), drivers);
            } catch (RuntimeException e) { Log.w(TAG, "console driver: " + e); now = ""; }
            LinearLayout r = row(label, now, v -> openForConsole(this, k));
            r.addView(chevron());
            list.addView(r);
        }
        share(list, all, drivers);
    }

    /** Under the consoles' rows: the picked driver for the others too (only where the player never chose one), and the way back. Nothing changes without a tap */
    private void share(LinearLayout list, List<String> all, List<DriverPort.Driver> drivers) {
        try {
            File app = DriverPort.selected(this);
            DriverPort.Driver d = app == null ? null : pickedDriver(drivers, app.getName());
            if (DriverPort.canShare(this, d)) {
                LinearLayout r = row(Lang.pick(this, "Use " + d.name + " in the other consoles too", "Usar " + d.name + " también en las otras consolas", "Usar " + d.name + " também nos outros consoles"),
                        Lang.pick(this, "You pick which ones. A console where you already chose a driver keeps it.", "Tú eliges en cuáles. Una consola donde ya elegiste un driver lo conserva.",
                                "Você escolhe em quais. Um console onde você já escolheu um driver fica com ele."), v -> offerShare(d, all));
                r.addView(chevron());
                list.addView(r);
            }
            List<String> on = DriverPort.shared(this);
            if (!on.isEmpty()) list.addView(row(Lang.pick(this, "Undo the shared driver", "Deshacer el driver compartido", "Desfazer o driver compartilhado"),
                    Lang.pick(this, "Goes back to how it was in: ", "Vuelve a como estaba en: ", "Volta a como estava em: ") + labels(on) + ".",
                    v -> offMain(() -> DriverPort.unshare(getApplicationContext()), this::render)));
        } catch (RuntimeException e) { Log.w(TAG, "shared driver: " + e); }
    }

    private static String labels(List<String> consoles) {
        StringBuilder s = new StringBuilder();
        for (String k : consoles) s.append(s.length() > 0 ? ", " : "").append(DriverPort.consoleLabel(k));
        return s.toString();
    }

    /** Work that reads the emulators' files, then the page's part when it still shows */
    private void offMain(Runnable work, Runnable then) {
        new Thread(() -> {
            try { work.run(); } catch (RuntimeException e) { Log.w(TAG, "shared driver: " + e); }
            ui.post(() -> { if (!isFinishing() && !isDestroyed()) then.run(); });
        }, "driver-share").start();
    }

    private void offerShare(DriverPort.Driver d, List<String> all) {
        List<String> free = new ArrayList<>(), own = new ArrayList<>(), old = new ArrayList<>();
        offMain(() -> {
            for (String k : all) {
                int s = DriverPort.shareState(this, k, d);
                if (s == 0) (DriverPort.shareFits(k) ? free : old).add(k); else if (s == 2) own.add(k);
            }
        }, () -> {
            StringBuilder m = new StringBuilder();
            if (free.isEmpty()) m.append(Lang.pick(this, "No other console can take it now.", "Ahora ninguna otra consola puede tomarlo.", "Agora nenhum outro console pode usá-lo."));
            else m.append(Lang.pick(this, "It is used from each console's next start, where it draws with Vulkan. We have not tried every driver in every console: if one looks worse, undo it here.",
                    "Se usa desde el próximo inicio de cada consola, donde dibuja con Vulkan. No hemos probado cada driver en cada consola: si alguna se ve peor, deshazlo aquí.",
                    "É usado a partir do próximo início de cada console, onde desenha com Vulkan. Não testamos cada driver em cada console: se algum ficar pior, desfaça aqui."));
            if (!own.isEmpty()) m.append("\n\n").append(Lang.pick(this, "They keep the driver you chose: ", "Conservan el driver que elegiste: ", "Ficam com o driver que você escolheu: ")).append(labels(own)).append('.');
            if (!old.isEmpty()) m.append("\n\n").append(Lang.pick(this, "Left out before Android 13, where a custom driver may close them: ", "Quedan fuera antes de Android 13, donde un driver propio puede cerrarlas: ",
                    "Ficam de fora antes do Android 13, onde um driver próprio pode fechá-los: ")).append(labels(old)).append('.');
            Sheet sheet = new Sheet(this);
            sheet.setTitle(Lang.pick(this, "Use " + d.name + " also in", "Usar " + d.name + " también en", "Usar " + d.name + " também em")).setMessage(m);
            if (free.isEmpty()) { sheet.setNegativeButton(Lang.any(this, "OK"), null).show(); return; }
            CharSequence[] items = new CharSequence[free.size()];
            boolean[] on = new boolean[items.length];
            for (int i = 0; i < items.length; i++) {
                boolean emu = DriverPort.consoleEmulator(free.get(i)) != null;
                on[i] = emu;   // Switch 2 has a working default of the app's: only when the player ticks it
                items[i] = DriverPort.consoleLabel(free.get(i)) + (emu ? "" : Lang.pick(this, " (now: the Turnip the app carries)", " (ahora: el Turnip que trae la app)", " (agora: o Turnip que vem no app)"));
            }
            sheet.setMultiChoiceItems(items, on, (x, w, c) -> on[w] = c)
                    .setPositiveButton(Lang.pick(this, "Use it there", "Usarlo ahí", "Usar neles"), (x, w) -> {
                        List<String> want = new ArrayList<>();
                        for (int i = 0; i < on.length; i++) if (on[i]) want.add(free.get(i));
                        offMain(() -> {
                            try { DriverPort.share(getApplicationContext(), d, want); } catch (IOException e) { Log.w(TAG, "shared driver: " + e); }
                        }, this::render);
                    }).setNegativeButton(Lang.any(this, "Cancel"), null).show();
        });
    }

    /** What a console's pick reads as: its default's name, System or the driver's */
    private String consoleChoiceText(String k, String pick, List<DriverPort.Driver> drivers) {
        if (pick == null) return consoleDefault(k);
        DriverPort.Driver d = pickedDriver(drivers, pick);
        return d == null ? "System" : d.name;
    }

    private String consoleDefault(String k) {
        String emu = DriverPort.consoleEmulator(k);
        return emu == null ? "Default (the Turnip build the app carries)" : "Set in " + emu;
    }

    /** 3DECKER-NX: a console's own page: its default, System and every installed driver; the ways to add one as on Switch's */
    private void consoleMain() {
        String label = console, emu = null;
        try { label = DriverPort.consoleLabel(console); emu = DriverPort.consoleEmulator(console); } catch (RuntimeException e) { Log.w(TAG, "console driver: " + e); }
        content.addView(PUi.header(this, PUi.back(this, v -> finish()), "GPU driver", label, null));
        PUi.add(content, PUi.body(this, emu == null
                ? "The drivers here are the same for every console: install one once and pick it for each. Your choice applies to Switch 2 games without a driver of their own, on their next start."
                : "The drivers here are the same for every console: install one once and pick it for each. Your choice applies the next time " + emu + " starts. A driver picked in " + emu + "'s own settings stays until you pick here again."), 4);
        List<DriverPort.Driver> drivers = new ArrayList<>();
        String chosen = null;
        try { drivers = DriverPort.installed(this); chosen = DriverPort.consolePick(this, console); }
        catch (RuntimeException e) { Log.w(TAG, "gpu drivers: " + e); }
        String system = null;
        try { system = DriverPort.systemChoice(); } catch (RuntimeException e) { Log.w(TAG, "gpu drivers: " + e); }
        String gpu = DriverPort.gpu();
        PUi.add(content, PUi.section(this, "On this phone"), PUi.SECTION_GAP);
        LinearLayout list = PUi.add(content, PUi.listCard(this), 8);
        boolean useDefault = chosen == null;
        String def = label;
        try { def = consoleDefault(console); } catch (RuntimeException e) { Log.w(TAG, "console driver: " + e); }
        list.addView(choice(def, emu == null ? "On Adreno phones, the Turnip build the app carries; on others, the phone's own driver."
                : "Leave the driver to " + emu + "'s own settings.", useDefault, null, true));
        boolean useSystem = !useDefault && (chosen.equals(system) || pickedDriver(drivers, chosen) == null);
        list.addView(choice("System", gpu != null ? "The phone's own driver for its " + gpu + "." : "The phone's own driver.", useSystem, null, false));
        for (DriverPort.Driver d : drivers) list.addView(choice(d.name, withProblem(about(d), problem(d)), d.dir.getName().equals(chosen), d, false));
        addDriver(gpu);
    }

    /** The ways to add a driver: the download sources, the app's folder, a zip from anywhere (an install is picked for the page's console or game) */
    private void addDriver(String gpu) {
        PUi.add(content, PUi.section(this, "Add a driver"), PUi.SECTION_GAP);
        String family = DriverMatch.family(gpu);
        if (gpu != null) PUi.add(content, PUi.small(this, "This phone's GPU is " + gpu + ". "
                + (family == null || family.equals(DriverMatch.XCLIPSE) ? "Check each release's supported GPUs."
                : family.equals(DriverMatch.MALI) ? MaliDriver.hint("mali".equals(dev.nxnative.android.BuildConfig.NX_FLAVOR))
                : "Look for drivers made for Adreno " + family + ".")), 8);
        LinearLayout sources = PUi.add(content, PUi.listCard(this), 8);
        String[][] all = new String[0][];
        try { all = DriverPort.sources(); } catch (RuntimeException e) { Log.w(TAG, "driver sources: " + e); }
        View focus = null;
        for (String[] s : all) {
            String about = ABOUT.get(s[0]);
            boolean own = s[0].equals(OwnDriver.REPO);   // 3DECKER-NX
            LinearLayout r = row(s[1], (about != null ? about + "\n" : "") + (own ? OwnDriver.advice(gpu).text + "\n" : "") + "github.com/" + s[0], v -> openSource(s));
            if (own) ownNew((LinearLayout) r.getChildAt(0));
            r.addView(chevron());
            sources.addView(r);
            if (s[0].equals(focusSource)) focus = r;
        }

        PUi.add(content, PUi.section(this, "From a file"), PUi.SECTION_GAP);
        LinearLayout files = PUi.add(content, PUi.listCard(this), 8);
        List<File> zips = new ArrayList<>();
        try { zips = DriverPort.zips(this); } catch (RuntimeException e) { Log.w(TAG, "driver zips: " + e); }
        for (File z : zips) {
            LinearLayout r = row(z.getName(), "In the app's driver folder.", null);
            Button b = PUi.button(this, "Install", PUi.Kind.TONAL, v -> installFile(z.getName(), () -> DriverPort.install(this, z)));
            b.setEnabled(!installing);
            r.addView(b);
            files.addView(r);
        }
        LinearLayout pick = row("Pick a zip file", "A driver zip with its meta.json, from anywhere on the phone.", v -> pickZip());
        pick.addView(chevron());
        files.addView(pick);
        if (installing) {
            ProgressBar bar = Strip.card(this);
            bar.setIndeterminate(true);
            PUi.add(content, bar, 12);
        } else if (fileResult != null) {
            PUi.add(content, PUi.status(this, fileResult, fileFailed ? R.color.bn_danger : R.color.bn_leaf), 12);
        }
        if (focus != null) { View f = focus; f.post(f::requestFocus); focusSource = null; }
    }

    /**
     * 3DECKER-NX: "Recommended for this phone" (DriverAdvice): the driver for this GPU, why, how sure, a second choice; Use picks it (an installed Turnip
     * build for a Turnip advice), Download opens its source
     */
    private void recommended(List<DriverPort.Driver> drivers, String chosen, boolean useDefault) {
        DriverAdvice.Advice ad = dev.nxnative.android.FirstSteps.advice(this, gameTitleId);
        if (ad == null) return;
        boolean es = Lang.spanish(this);
        PUi.add(content, PUi.section(this, es ? "Recomendado para este teléfono" : "Recommended for this phone"), PUi.SECTION_GAP);
        LinearLayout card = PUi.add(content, PUi.card(this), 8);
        card.setPadding(PUi.dp(this, 18), PUi.dp(this, 14), PUi.dp(this, 18), PUi.dp(this, 14));
        String gpu = DriverPort.gpu();
        card.addView(PUi.text(this, "★ " + (es ? ad.es : ad.en), 17, R.color.bn_text, 700));
        String sure = es ? (ad.confidence == DriverAdvice.HIGH ? "Confianza alta" : ad.confidence == DriverAdvice.MEDIUM ? "Confianza media" : "Confianza baja")
                : (ad.confidence == DriverAdvice.HIGH ? "High confidence" : ad.confidence == DriverAdvice.MEDIUM ? "Medium confidence" : "Low confidence");
        PUi.add(card, PUi.small(this, PUi.joined(Lang.pick(this, "For your ", "Para tu ", "Para a sua ") + gpu, Lang.any(this, sure), Lang.pick(this, "reviewed in ", "revisado en ", "revisado em ") + DriverAdvice.REVIEWED)), 2);   // 3DECKER-NX: how fresh the advice is
        PUi.add(card, PUi.body(this, es ? ad.whyEs : ad.whyEn), 8);
        if (ad.altEn != null) PUi.add(card, PUi.small(this, es ? ad.altEs : ad.altEn), 6);
        // what it is now, and the buttons
        DriverPort.Driver now = useDefault ? null : pickedDriver(drivers, chosen);
        DriverPort.Driver fit = null;
        if (!ad.system) {
            if (DriverAdvice.fits(ad, now == null ? null : now.name)) fit = now;
            else for (DriverPort.Driver d : drivers) if (DriverAdvice.fits(ad, d.name)) { fit = d; break; }
        }
        boolean inUse = !useDefault && (ad.system ? now == null : fit != null && fit == now);
        LinearLayout row = new LinearLayout(this);   // the buttons one under the other: a driver's name can be long on a folded phone
        row.setOrientation(LinearLayout.VERTICAL);
        if (inUse) PUi.add(card, PUi.status(this, (es ? "En uso" : "In use") + (fit != null ? ": " + fit.name : ""), R.color.bn_leaf), 10);
        else if (ad.system) row.addView(PUi.button(this, es ? "Usar el driver del sistema" : "Use the system driver", PUi.Kind.PRIMARY, v -> pick(null, false)), PUi.wrap());
        else if (fit != null) { DriverPort.Driver f = fit; row.addView(PUi.button(this, Lang.pick(this, "Use " + f.name, "Usar " + f.name, "Usar " + f.name), PUi.Kind.PRIMARY, v -> pick(f, false)), PUi.wrap()); }
        if (ad.repo != null && (fit == null || !ad.system)) {
            String[] src = null;
            try { for (String[] s : DriverPort.sources()) if (s[0].equals(ad.repo)) src = s; } catch (RuntimeException e) { Log.w(TAG, "driver sources: " + e); }
            if (src != null) {
                String[] s = src;
                if (row.getChildCount() > 0) row.addView(new View(this), new LinearLayout.LayoutParams(1, PUi.dp(this, 8)));
                row.addView(PUi.button(this, fit == null && !ad.system ? (es ? "Descargar de " : "Download from ") + s[1] : (es ? "Otras versiones" : "Other versions"),
                        fit == null && !ad.system ? PUi.Kind.PRIMARY : PUi.Kind.TONAL, v -> openSource(s)), PUi.wrap());
            }
        }
        if (row.getChildCount() > 0) PUi.add(card, row, 10);
    }

    private static DriverPort.Driver pickedDriver(List<DriverPort.Driver> drivers, String folder) {
        for (DriverPort.Driver d : drivers) if (d.dir.getName().equals(folder)) return d;
        return null;
    }

    private static String driverName(List<DriverPort.Driver> drivers, String folder) {
        DriverPort.Driver d = pickedDriver(drivers, folder);
        return d == null ? "System" : d.name;
    }

    /** A known bad build's line for this phone (KnownDrivers through DriverPort.problem), null for none */
    private String problem(DriverPort.Driver d) {
        try { return DriverPort.problem(this, d); } catch (RuntimeException e) { Log.w(TAG, "driver problem: " + e); return null; }
    }

    /** The line under a driver's name with a known problem after it, in the danger colour */
    private CharSequence withProblem(String about, String problem) {
        if (problem == null) return about;
        android.text.SpannableStringBuilder s = new android.text.SpannableStringBuilder(Lang.any(this, about));   // 3DECKER-NX: a styled text is not translated later
        problem = Lang.any(this, problem);
        if (s.length() > 0) s.append('\n');
        int from = s.length();
        s.append(problem);
        s.setSpan(new android.text.style.ForegroundColorSpan(getColor(R.color.bn_danger)), from, s.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        return s;
    }

    /** A driver's line under its name: version and author, and the app's recommendation */
    private static String about(DriverPort.Driver d) {
        StringBuilder s = new StringBuilder();
        if (!d.version.isEmpty()) s.append("Version ").append(d.version);
        if (!d.author.isEmpty()) s.append(s.length() > 0 ? ", by " : "By ").append(d.author);
        if (s.length() > 0) s.append('.');
        if (d.recommended) s.append(s.length() > 0 ? " " : "").append("Recommended for this phone.");
        if (d.bundledS2) s.append(s.length() > 0 ? "\n" : "").append("Bundled for Switch 2: the app installs it for Switch 2 games.");   // 3DECKER-NX: the shared store
        return s.toString();
    }

    /** A driver to pick: a radio, its name over its line, Remove beside a custom one */
    private LinearLayout choice(String title, CharSequence line, boolean on, DriverPort.Driver d, boolean useDefault) {
        LinearLayout r = row(title, line, v -> pick(d, useDefault));
        RadioButton radio = new RadioButton(this);
        radio.setChecked(on);
        radio.setClickable(false);
        radio.setFocusable(false);
        radio.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        r.addView(radio, 0);
        r.setContentDescription(title + (on ? ", in use" : ""));
        if (d != null) r.addView(PUi.button(this, "Remove", PUi.Kind.QUIET, v -> remove(d)));
        return r;
    }

    private void select(Context c, DriverPort.Driver d, boolean useDefault) {
        if (console != null) {
            DriverPort.consolePick(c, console, useDefault ? null : d == null ? DriverPort.systemChoice() : d.dir.getName());
        } else if (gameTitleId == null) {
            DriverPort.select(c, d);
        } else {
            String value = useDefault ? null : d == null ? DriverPort.systemChoice() : d.dir.getName();
            DriverPort.gameChoice(c, gameTitleId, value);
        }
    }

    private void pick(DriverPort.Driver d, boolean useDefault) {
        if (installing) return;
        if (!useDefault && DriverPort.otherGpu(this, d)) {   // 3DECKER-NX: a Turnip on a Mali phone (report #352): no game starts with it
            new Sheet(this).setTitle(GpuDriver.otherGpuTitle()).setMessage(GpuDriver.otherGpuNotice(this, d.info))
                    .setPositiveButton("Use the system driver", (x, w) -> pickNow(null, false))
                    .setNeutralButton("Pick it anyway", (x, w) -> { GpuDriver.ignore(this, d.info); pickNow(d, false); })
                    .setNegativeButton("Cancel", null).show();
            return;
        }
        if (!useDefault && d != null && GpuDriver.asksFamily(this, d.info)) {   // 3DECKER-NX: another Adreno family's (report #539): used only when the player ignores the warning
            new Sheet(this).setTitle(GpuDriver.otherGpuTitle()).setMessage(GpuDriver.familyNotice(this, d.info))
                    .setPositiveButton("Choose another", null)
                    .setNeutralButton("Ignore and use it", (x, w) -> { GpuDriver.ignore(this, d.info); pickNow(d, false); }).show();
            return;
        }
        pickNow(d, useDefault);
    }

    private void pickNow(DriverPort.Driver d, boolean useDefault) {
        try { select(this, d, useDefault); } catch (RuntimeException e) { Log.w(TAG, "pick driver: " + e); }
        Haptics.quiet(150);
        render();
    }

    private void remove(DriverPort.Driver d) {
        if (installing) return;
        PUi.confirmDanger(this, "Remove " + d.name + "?", "Will be deleted: the app's copy of this driver.\n\nKept: the zip you installed it from, your games, packs and saves. "
                + "This removes the driver for every game in the app. Games that picked it will use System.", "Remove driver", () -> {
            if (installing) return;
            try { DriverPort.remove(this, d); } catch (RuntimeException e) { Log.w(TAG, "remove driver: " + e); }
            render();
        });
    }

    private void pickZip() {
        if (installing) return;
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")   // some providers label zips otherwise
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[] {"application/zip", "application/x-zip-compressed", "application/octet-stream"}), REQ_ZIP);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != REQ_ZIP || result != RESULT_OK || data == null || data.getData() == null) return;
        Uri u = data.getData();
        String name = u.getLastPathSegment() == null ? "the zip" : u.getLastPathSegment().replaceAll(".*[/:]", "");
        installFile(name, () -> DriverPort.install(this, u));
    }

    private interface Install { DriverPort.Driver run() throws IOException; }

    /** A zip from the phone: installed and picked off the main thread, the result on the main page */
    private void installFile(String name, Install install) {
        if (installing) return;
        installing = true;
        fileResult = null;
        render();
        new Thread(() -> {
            String msg; boolean failed = false;
            try { DriverPort.Driver d = install.run(); msg = pickInstalled(this, d); }
            catch (Throwable e) { failed = true; msg = "Not installed: " + reason(e) + ". The drivers and your choice are as they were."; Log.w(TAG, "driver " + name + ": " + e); }
            String m = msg; boolean f = failed;
            ui.post(() -> { fileResult = m; fileFailed = f; installFinished(); });
        }, "peanuts-driver-file").start();
    }

    // ---- A source's page ----

    private void openSource(String[] s) { source = s; shown = SHOWN; render(); content.post(() -> { View b = content.findFocus(); if (b == null) content.requestFocus(); }); }

    private void closeSource() { focusSource = source[0]; source = null; render(); }

    private void sourcePage() {
        String repo = source[0];
        content.addView(PUi.header(this, PUi.back(this, v -> closeSource()), source[1], "github.com/" + repo, null));
        String about = ABOUT.get(repo);
        if (about != null) PUi.add(content, PUi.body(this, about), 4);
        if (repo.equals(OwnDriver.REPO)) {   // 3DECKER-NX: for whom it is, before its files
            OwnDriver.Advice ad = OwnDriver.advice(DriverPort.gpu());
            PUi.add(content, PUi.status(this, ad.text, ad.kind == OwnDriver.TESTED ? R.color.bn_leaf : ad.kind == OwnDriver.NO ? R.color.bn_danger : R.color.bn_text_2), 10);
            PUi.add(content, PUi.small(this, OwnDriver.GAMES), 6);
            ownNew(content);
        }
        Read r = READ.get(repo);
        if (r == null || System.currentTimeMillis() - r.at > CACHE_MS) { load(repo); r = null; }
        if (r == null) {
            ProgressBar bar = Strip.card(this);
            bar.setIndeterminate(true);
            PUi.add(content, bar, 20);
            return;
        }
        if (r.error != null) {
            PUi.add(content, PUi.body(this, "The releases did not load: " + r.error + ". Check the connection and try again."), 16);
            LinearLayout row = PUi.row(this);
            row.addView(PUi.button(this, "Try again", PUi.Kind.TONAL, v -> { READ.remove(repo); render(); }), PUi.wrap());
            PUi.add(content, row, 10);
            return;
        }
        if (r.releases.isEmpty()) { PUi.add(content, PUi.body(this, "This source has no driver zips in its releases."), 16); return; }
        String phone = DriverMatch.family(DriverPort.gpu());
        Map<String, String> from = installedFrom();
        for (int i = 0; i < r.releases.size() && i < shown; i++) PUi.add(content, release(r.releases.get(i), phone, from), i == 0 ? 16 : 12);
        if (r.releases.size() > shown) {
            LinearLayout row = PUi.row(this);
            row.addView(PUi.button(this, "Show older releases", PUi.Kind.TONAL, v -> { shown += SHOWN; render(); }), PUi.wrap());
            PUi.add(content, row, 12);
        }
    }

    /** 3DECKER-NX: "New date available", when an older one of the own driver is installed; only said, a tap on Install is what installs it */
    private void ownNew(LinearLayout to) {
        String d = null;
        try { d = DriverPort.ownNewer(this); } catch (RuntimeException e) { Log.w(TAG, "own driver: " + e); }
        if (d != null) PUi.add(to, PUi.status(this, "New date available: " + d, R.color.bn_leaf), 4);
    }

    /** A release, short: its name and date, Notes and Install on the right (with several files: Notes there, the files below, each with Install); the
     *  notes open under it */
    private View release(Release r, String phone, Map<String, String> from) {
        LinearLayout card = PUi.card(this);
        card.setPaddingRelative(PUi.dp(this, 18), PUi.dp(this, 12), PUi.dp(this, 12), PUi.dp(this, 12));
        String when = (r.prerelease ? Lang.any(this, "Pre-release") + ", " : "") + day(this, r.date);
        TextView notes = null;
        Button toggle = null;
        if (!r.notes.trim().isEmpty()) {
            String key = source[0] + "\n" + r.title;
            TextView n = notes = GitHubTextStyle.view(this, r.notes);
            n.setFocusable(false);   // the buttons are the stops; the page scrolls with them
            n.setPadding(0, 0, 0, 0);
            n.setVisibility(openNotes.contains(key) ? View.VISIBLE : View.GONE);
            Button t = toggle = PUi.button(this, openNotes.contains(key) ? "Hide notes" : "Notes", PUi.Kind.QUIET, null);
            t.setOnClickListener(v -> {
                boolean open = !openNotes.remove(key);
                if (open) openNotes.add(key);
                n.setVisibility(open ? View.VISIBLE : View.GONE);
                t.setText(open ? "Hide notes" : "Notes");
            });
        }
        if (r.assets.size() == 1) card.addView(file(r.assets.get(0), r.title, when, phone, from, toggle));
        else {
            LinearLayout head = PUi.row(this);
            LinearLayout col = new LinearLayout(this);
            col.setOrientation(LinearLayout.VERTICAL);
            col.addView(PUi.text(this, r.title, 17, R.color.bn_text, 700));
            col.addView(PUi.small(this, when + ", " + r.assets.size() + " " + Lang.any(this, "files") + "."));
            head.addView(col, PUi.weight());
            if (toggle != null) head.addView(toggle);
            card.addView(head);
        }
        if (notes != null) PUi.add(card, notes, 10);
        if (r.assets.size() > 1) for (Asset a : r.assets) PUi.add(card, file(a, null, null, phone, from, null), 12);
        return card;
    }

    /** A file's row: its name over its size and GPUs (a release's only file: the release's name, and its date first), Install on the right; under it,
     *  its progress or its result */
    private View file(Asset a, String title, String when, String phone, Map<String, String> from, View beside) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        LinearLayout top = PUi.row(this);
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.addView(title != null ? PUi.text(this, title, 17, R.color.bn_text, 700) : PUi.text(this, a.name, 15, R.color.bn_text, 600));
        String gpus = DriverMatch.words(a.gpus);
        boolean other = DriverMatch.otherGpu(a.gpus, phone);
        col.addView(PUi.small(this, (when != null ? when + ", " : "") + mb(a.size) + (gpus.isEmpty() ? "." : ", " + Lang.any(this, "for") + " " + gpus.replace(" and ", " " + Lang.any(this, "and") + " ") + ".")));
        boolean installed = from.containsKey(a.url);
        boolean mine = job != null && job.url.equals(a.url);
        if (other) PUi.add(col, PUi.status(this, "Not made for this phone's " + DriverPort.gpu(), R.color.bn_danger), 2);
        else if (installed && !(mine && job.finished)) PUi.add(col, PUi.status(this, "Installed from this file", R.color.bn_leaf), 2);   // else the install's own line says it
        top.addView(col, PUi.weight());
        Button b = PUi.button(this, installed ? "Install again" : "Install", other || installed ? PUi.Kind.TONAL : PUi.Kind.PRIMARY, v -> {
            if (!other) { download(a); return; }
            new Sheet(this).setTitle("Install " + a.name + "?").setMessage("It is made for " + gpus + ". This phone's GPU is " + DriverPort.gpu()
                    + ", so games may not start with it. You can pick System again at any time.").setPositiveButton("Install", (d, w) -> download(a)).setNegativeButton("Cancel", null).show();
        });
        b.setEnabled(!installing);
        if (beside != null) top.addView(beside);
        top.addView(b);
        box.addView(top);
        if (mine) {
            if (!job.finished) {
                jobBar = Strip.card(this);
                jobText = PUi.small(this, "");
                PUi.add(box, jobBar, 8);
                PUi.add(box, jobText, 4);
                progress();
            } else {
                PUi.add(box, PUi.status(this, job.result, job.failed ? R.color.bn_danger : R.color.bn_leaf), 8);
            }
        }
        return box;
    }

    private void progress() {
        if (jobBar == null || job == null) return;
        jobBar.setIndeterminate(job.total <= 0);
        if (job.total > 0) { jobBar.setMax(1000); jobBar.setProgress((int) (job.done * 1000 / job.total)); }
        jobText.setText(job.done >= job.total && job.total > 0 ? "Installing" : mb(job.done) + " of " + mb(job.total));
    }

    /** Downloads a file into the cache with its progress, installs it through upstream and picks it */
    private void download(Asset a) {
        if (installing) return;
        installing = true;
        Job j = job = new Job(a.url);
        j.total = a.size;
        render();
        Context app = getApplicationContext();
        new Thread(() -> {
            String msg; boolean failed = false;
            File tmp = null;
            try {
                if (a.size > MAX_ZIP) throw new IOException("the file is larger than 512 MB, so it is no driver package");
                tmp = File.createTempFile("driver-", ".zip", app.getCacheDir());
                HttpsURLConnection c = open(a.url, "application/octet-stream");
                long last = 0;
                java.security.MessageDigest md = dev.peanuts.update.ApkDownload.digest();
                try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(tmp)) {
                    byte[] buf = new byte[1 << 16];
                    int k;
                    while ((k = in.read(buf)) > 0) {
                        j.done += k;
                        if (j.done > MAX_ZIP) throw new IOException("the download is larger than 512 MB, so it is no driver package");
                        out.write(buf, 0, k);
                        md.update(buf, 0, k);
                        long now = System.currentTimeMillis();
                        if (now - last > 250) { last = now; ui.post(this::progress); }
                    }
                } finally { c.disconnect(); }
                ui.post(this::progress);
                // 3DECKER-NX: a driver is native code every game loads: a file that is not the one GitHub lists is not installed
                if (a.sha256 != null && !dev.peanuts.update.ApkDownload.hex(md).equals(a.sha256)) throw new IOException("the download does not match GitHub's checksum, try again");
                DriverPort.Driver d;
                try (InputStream in = new FileInputStream(tmp)) { d = DriverPort.install(app, in, a.name.replaceAll("(?i)(\\.adpkg)?\\.zip$", "")); }
                String said = pickInstalled(app, d);
                prefs().edit().putString(a.url, d.dir.getName()).apply();
                msg = said;
            } catch (Throwable e) {
                failed = true;
                msg = "Not installed: " + reason(e) + ". The drivers and your choice are as they were.";
                Log.w(TAG, "driver download " + a.url + ": " + e);
            } finally { if (tmp != null && !tmp.delete()) tmp.deleteOnExit(); }
            String m = msg; boolean f = failed;
            ui.post(() -> { j.finished = true; j.result = m; j.failed = f; installFinished(); });
        }, "peanuts-driver-download").start();
    }

    /** Picks a driver just installed (not one for another GPU: it stays in the list) and says so */
    private String pickInstalled(Context c, DriverPort.Driver d) {
        if (d != null && GpuDriver.asks(c, d.info)) return GpuDriver.notPicked(c, d.info);
        select(c, d, false);
        return installedMessage(d);
    }

    private String installedMessage(DriverPort.Driver d) {
        return "Installed and picked " + d.name + (gameTitleId == null ? "." : " for this game.")
                + " It applies from the next game start.";
    }

    private void load(String repo) {
        new Thread(() -> {
            Read r = new Read();
            try {
                r.releases = repo.equals(OwnDriver.REPO) ? ownReleases() : releases(repo);
                if (repo.equals(OwnDriver.REPO) && !r.releases.isEmpty()) DriverPort.ownSeen(getApplicationContext(), r.releases.get(0).date.replace('-', '.'));
            }
            catch (Throwable e) { r.error = reason(e); r.releases = new ArrayList<>(); Log.w(TAG, "driver releases " + repo + ": " + e); }
            ui.post(() -> { READ.put(repo, r); if (source != null && source[0].equals(repo) && !isFinishing() && !isDestroyed()) render(); });
        }, "peanuts-driver-releases").start();
    }

    /** 3DECKER-NX: the own driver's releases (OwnDriver), newest date first: the tags in one request, then one for each date shown. A tag without a release is left out; a
     *  request that fails after the first release ends the list there */
    static List<Release> ownReleases() throws Exception {
        List<Release> out = new ArrayList<>();
        for (String date : OwnDriver.dates(text(OwnDriver.tagsUrl()))) {
            OwnDriver.Found f;
            try { f = OwnDriver.found(text(OwnDriver.releaseUrl(date))); }
            catch (java.io.FileNotFoundException e) { continue; }
            catch (IOException e) { if (out.isEmpty()) throw e; Log.w(TAG, "own driver " + date + ": " + e); break; }
            if (f == null) continue;
            Release r = new Release("3decker-NX Turnip " + f.date, f.date.replace('.', '-'), f.notes, f.prerelease);
            Asset a = new Asset(f.file, f.url, f.size);
            a.sha256 = f.sha256;
            r.assets.add(a);
            out.add(r);
        }
        return out;
    }

    private static String text(String url) throws IOException {
        HttpsURLConnection c = open(url, "application/vnd.github+json");
        try (InputStream in = c.getInputStream()) { return new String(dev.nxnative.android.Streams.readAll(in), StandardCharsets.UTF_8); }
        finally { c.disconnect(); }
    }

    /** A source's releases with .zip files, newest first (GitHub's order); network, off the main thread */
    static List<Release> releases(String repo) throws Exception {
        HttpsURLConnection c = open("https://api.github.com/repos/" + repo + "/releases?per_page=30", "application/vnd.github+json");
        String body;
        try (InputStream in = c.getInputStream()) { body = new String(dev.nxnative.android.Streams.readAll(in), StandardCharsets.UTF_8); }
        finally { c.disconnect(); }
        List<Release> out = new ArrayList<>();
        JSONArray rel = new JSONArray(body);
        for (int k = 0; k < rel.length(); k++) {
            JSONObject o = rel.getJSONObject(k);
            if (o.optBoolean("draft")) continue;
            String tag = o.optString("tag_name", ""), name = o.optString("name", "").trim(), notes = o.isNull("body") ? "" : o.optString("body", "");
            String title = name.isEmpty() ? tag : name;
            if (!title.contains(" ")) title = title.replaceAll("(?i)(\\.adpkg)?(\\.zip)?$", "").replace('_', ' ');   // a file's name as the release's: "turnip mrpurple T30-toasted"
            Release r = new Release(title, o.optString("published_at", ""), notes, o.optBoolean("prerelease"));
            JSONArray as = o.optJSONArray("assets");
            for (int j = 0; as != null && j < as.length(); j++) {
                JSONObject a = as.getJSONObject(j);
                String n = a.optString("name", ""), url = a.optString("browser_download_url", "");
                if (n.toLowerCase(Locale.ROOT).endsWith(".zip") && url.startsWith("https://") && DriverMatch.loads(n)) {
                    Asset z = new Asset(n, url, a.optLong("size", 0));
                    String dg = a.optString("digest", "");
                    if (dg.matches("sha256:[0-9a-fA-F]{64}")) z.sha256 = dg.substring(7).toLowerCase(Locale.ROOT);
                    r.assets.add(z);
                }
            }
            if (r.assets.isEmpty()) continue;
            List<String> names = new ArrayList<>();
            for (Asset a : r.assets) names.add(a.name);
            for (Asset a : r.assets) a.gpus = DriverMatch.forFile(a.name, names, r.title + " " + tag, notes, repo);
            out.add(r);
        }
        return out;
    }

    private static HttpsURLConnection open(String url, String accept) throws IOException {
        URL u = new URL(url);
        if (!"https".equals(u.getProtocol())) throw new IOException("not an https address");
        HttpsURLConnection c = (HttpsURLConnection) u.openConnection();
        c.setRequestProperty("User-Agent", "PeanutsNative-driver-page");
        c.setRequestProperty("Accept", accept);
        c.setConnectTimeout(15000);
        c.setReadTimeout(30000);
        c.setInstanceFollowRedirects(true);   // a release file redirects to GitHub's storage (https to https)
        int code = c.getResponseCode();
        if (code == 403 || code == 429) { c.disconnect(); throw new IOException("GitHub's limit for this hour is reached"); }
        if (code == 404) { c.disconnect(); throw new java.io.FileNotFoundException("GitHub answered 404"); }   // 3DECKER-NX: told apart by ownReleases
        if (code != 200) { c.disconnect(); throw new IOException("GitHub answered " + code); }
        return c;
    }

    /** A failure for the page: what went wrong in a few words (the details go to the log) */
    private static String reason(Throwable e) {
        if (e instanceof UnknownHostException || e instanceof ConnectException) return "no connection to GitHub";
        if (e instanceof SocketTimeoutException) return "GitHub did not answer in time";
        String m = e.getMessage();
        return m != null && !m.isEmpty() ? m : e.getClass().getSimpleName();
    }

    // ---- small parts ----

    /** Which release file each installed driver came from (its address → the driver's folder), as long as the driver is still installed */
    private Map<String, String> installedFrom() {
        Map<String, String> out = new HashMap<>();
        List<String> dirs = new ArrayList<>();
        try { for (DriverPort.Driver d : DriverPort.installed(this)) dirs.add(d.dir.getName()); } catch (RuntimeException e) { return out; }
        for (Map.Entry<String, ?> e : prefs().getAll().entrySet()) if (e.getValue() instanceof String && dirs.contains(e.getValue())) out.put(e.getKey(), (String) e.getValue());
        return out;
    }

    private SharedPreferences prefs() { return getSharedPreferences("peanuts_drivers", MODE_PRIVATE); }

    /** A list row: a title over a line or two; with l, the whole row is the target */
    private LinearLayout row(CharSequence title, CharSequence line, View.OnClickListener l) {
        LinearLayout r = PUi.row(this);
        r.setPadding(PUi.dp(this, 12), PUi.dp(this, 10), PUi.dp(this, 12), PUi.dp(this, 10));
        r.setMinimumHeight(PUi.dp(this, 60));
        if (l != null) {
            r.setBackground(PUi.ripple(this, PUi.round(Color.TRANSPARENT, PUi.dp(this, 14), 0, 0)));
            r.setOnClickListener(Haptics.on(Haptics.Word.TICK, l));
            r.setFocusable(true);
        }
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setPaddingRelative(PUi.dp(this, 6), 0, PUi.dp(this, 8), 0);
        col.addView(PUi.text(this, title, 16, R.color.bn_text, 600));
        if (line != null && line.length() > 0) col.addView(PUi.small(this, line));
        r.addView(col, PUi.weight());
        return r;
    }

    private View chevron() {
        android.widget.ImageView ch = new android.widget.ImageView(this);
        ch.setImageDrawable(PUi.icon(this, R.drawable.ic_chevron, R.color.bn_text_2));
        ch.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        ch.setLayoutParams(new LinearLayout.LayoutParams(PUi.dp(this, 20), PUi.dp(this, 20)));
        return ch;
    }

    private static String mb(long bytes) { return bytes >= 1 << 20 ? String.format(Locale.US, "%.1f MB", bytes / 1048576.0) : String.format(Locale.US, "%.0f KB", bytes / 1024.0); }

    /** "2026-08-17T12:38:01Z" → "17 Aug 2026" */
    private static String day(android.content.Context c, String date) {   // 3DECKER-NX: the month in the app's language
        try { return java.time.LocalDate.parse(date.substring(0, 10)).format(java.time.format.DateTimeFormatter.ofPattern(Lang.datePattern(Lang.lang(c), "d MMM yyyy"), "ar".equals(Lang.lang(c)) ? Lang.locale(c) : Lang.translated(c) ? Locale.forLanguageTag(Lang.lang(c)) : Locale.ENGLISH)); }
        catch (RuntimeException e) { return date; }
    }

}
