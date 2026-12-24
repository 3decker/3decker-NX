package dev.nxnative.android;
// 3DECKER-NX: new file. A game's history for players (HistoryStore, changes/README.md):
//  - card(): the game page's card "Lo que se ha trabajado en este juego" (the owner's design A): the history icon, the title and a count pill; the newest
//    three changes as a timeline (a circle in the kind's colour with its icon, a line down to the next), each with its version chip, "kind · date", a
//    status pill and its title; a tap opens the rest of the text and its reports. "See all N changes" opens the full list; under it "Is something still
//    happening in this game?" with Report it (FeedbackFlow).
//  - badge(): the page header's cyan pill "Improved in 1.5.5" when the newest version changed the game; it opens the full list.
//  - open(): the full list (design C), a page of its own (a full-screen dialog): a search box, the kind tabs with their counts (All, Fixes, Speed,
//    Graphics, Crashes, and Sound and Controls when the game has some), the status chips, "Only what affects my phone (tier)" when the phone's tier is
//    known, and the changes grouped by version under a header that stays at the top while its group scrolls; each one opens in place with its reports and
//    "Still happening? Report it".
// Status and kind colours are fills with dark text or a dark icon on them (at least 7:1), the same in every theme; the rest uses the theme's colours.

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.text.Editable;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.transition.AutoTransition;
import android.transition.TransitionManager;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import dev.peanuts.ui.Icons;
import dev.peanuts.ui.Lang;

final class HistoryCard {
    private HistoryCard() {}

    /** The dark ink on a coloured fill (the mock-up's #0e1420), and the accent's text */
    static final int INK = 0xFF0E1420, ON_ACCENT = 0xFF1A1033, CYAN = 0xFF4CC9F0, ON_CYAN = 0xFF0B1A24;

    // ---- Words, colours and icons ----

    static int statusColor(String s) {
        switch (s) {
            case HistoryStore.FIXED: return 0xFF5AD18A;
            case HistoryStore.TESTING: return 0xFFF2B54A;
            case HistoryStore.KNOWN: return 0xFFFF8A8A;
            default: return 0xFF7AB4FF;
        }
    }

    static int kindColor(String k) {
        switch (k) {
            case HistoryStore.FIX: return 0xFF5AD18A;
            case HistoryStore.PERF: return 0xFFF2B54A;
            case HistoryStore.GFX: return 0xFF7AB4FF;
            case HistoryStore.STABILITY: return 0xFFB69CFF;
            case HistoryStore.SOUND: return 0xFFFF9ECF;
            case HistoryStore.CONTROLS: return 0xFFFFB37A;
            default: return CYAN;
        }
    }

    static String kindIcon(String k) {
        switch (k) {
            case HistoryStore.FIX: return "wrench";
            case HistoryStore.PERF: return "bolt";
            case HistoryStore.GFX: return "picture";
            case HistoryStore.STABILITY: return "shield";
            case HistoryStore.SOUND: return "sound";
            case HistoryStore.CONTROLS: return "controller";
            default: return "star";
        }
    }

    static String kindLabel(Context c, String k) {
        switch (k) {
            case HistoryStore.FIX: return Lang.pick(c, "Fix", "Arreglo", "Correção");
            case HistoryStore.PERF: return Lang.pick(c, "Performance", "Rendimiento", "Desempenho");
            case HistoryStore.GFX: return Lang.pick(c, "Graphics", "Gráficos", "Gráficos");
            case HistoryStore.STABILITY: return Lang.pick(c, "Stability", "Estabilidad", "Estabilidade");
            case HistoryStore.SOUND: return Lang.pick(c, "Sound", "Sonido", "Som");
            case HistoryStore.CONTROLS: return Lang.pick(c, "Controls", "Controles", "Controles");
            default: return Lang.pick(c, "New", "Nuevo", "Novo");
        }
    }

    /** A tab's word (the full list): All, Fixes, Speed, Graphics, Crashes, Sound, Controls */
    static String tabLabel(Context c, String k) {
        if (k == null) return Lang.pick(c, "All", "Todo", "Tudo");
        switch (k) {
            case HistoryStore.FIX: return Lang.pick(c, "Fixes", "Arreglos", "Correções");
            case HistoryStore.PERF: return Lang.pick(c, "Speed", "Velocidad", "Velocidade");
            case HistoryStore.STABILITY: return Lang.pick(c, "Crashes", "Cierres", "Fechamentos");
            default: return kindLabel(c, k);
        }
    }

    static String statusLabel(Context c, String s) {
        switch (s) {
            case HistoryStore.FIXED: return Lang.pick(c, "Fixed", "Arreglado", "Corrigido");
            case HistoryStore.TESTING: return Lang.pick(c, "Being tested", "En prueba", "Em teste");
            case HistoryStore.KNOWN: return Lang.pick(c, "Known issue", "Problema conocido", "Problema conhecido");
            default: return Lang.pick(c, "Improved", "Mejorado", "Melhorado");
        }
    }

    static String tierLabel(Context c, String t) {
        if (HistoryStore.LOW.equals(t)) return Lang.pick(c, "entry level", "gama baja", "básico");
        if (HistoryStore.MID.equals(t)) return Lang.pick(c, "mid range", "gama media", "intermediário");
        if (HistoryStore.HIGH.equals(t)) return Lang.pick(c, "high end", "gama alta", "topo de linha");
        return t;
    }

    /** "20 dic", or "not released yet" for the version still being made */
    static String date(Context c, String d) {
        if (d == null || d.equals("-") || d.equals("?")) return Lang.pick(c, "not released yet", "sin publicar", "não publicada");
        try {
            java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyy-MM-dd", Locale.ROOT);
            return Lang.date(c, "d MMM yyyy", f.parse(d).getTime());
        } catch (java.text.ParseException e) {
            return d;
        }
    }

    static String text(Context c, HistoryStore.Entry e) { return e.text(Lang.lang(c)); }

    private static String t(Context c, String en) { return Lang.any(c, en); }

    /** Text on the theme's accent: the mock-up's dark violet on a light accent (3decker's violet), white on a dark one (a light theme's), whichever reads better */
    static int onAccent(Context c) {
        int bg = Ui.col(c, R.color.bn_accent);
        return contrast(bg, ON_ACCENT) >= contrast(bg, Color.WHITE) ? ON_ACCENT : Color.WHITE;
    }

    /** WCAG contrast ratio of two opaque colours */
    static double contrast(int a, int b) {
        double x = luminance(a), y = luminance(b);
        return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
    }

    private static double luminance(int c) {
        double[] v = {Color.red(c) / 255.0, Color.green(c) / 255.0, Color.blue(c) / 255.0};
        for (int i = 0; i < 3; i++) v[i] = v[i] <= 0.03928 ? v[i] / 12.92 : Math.pow((v[i] + 0.055) / 1.055, 2.4);
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
    }

    /** A frame whose child is at most maxDp wide, centred (the full list on the Fold's open screen and in landscape), at any width the window takes later */
    static final class Capped extends FrameLayout {
        private final int max;
        Capped(Context c, int maxDp) { super(c); max = Ui.dp(c, maxDp); }
        @Override protected void onMeasure(int ws, int hs) {
            int w = MeasureSpec.getSize(ws);
            if (w > max && MeasureSpec.getMode(ws) != MeasureSpec.UNSPECIFIED) {
                super.onMeasure(MeasureSpec.makeMeasureSpec(max, MeasureSpec.EXACTLY), hs);
                setMeasuredDimension(w, getMeasuredHeight());
                return;
            }
            super.onMeasure(ws, hs);
        }
        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int inset = Math.max(0, (r - l - max) / 2);
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                v.layout(inset, 0, inset + v.getMeasuredWidth(), v.getMeasuredHeight());
            }
        }
    }

    /** "1 change", "6 changes" in the app's language */
    static String changes(Context c, int n) {
        return n == 1 ? Lang.pick(c, "1 change", "1 cambio", "1 mudança") : Lang.pick(c, n + " changes", n + " cambios", n + " mudanças");
    }

    /** A Peanuts icon in one colour (null when the build has none) */
    static Drawable icon(Context c, String name, int color) {
        Drawable d = Icons.get(c, name, Icons.Ink.NORMAL);
        if (d == null) return null;
        d = d.mutate();
        d.setTint(color);
        return d;
    }

    private static ImageView iconView(Context c, String name, int color, int sizeDp) {
        ImageView v = new ImageView(c);
        v.setImageDrawable(icon(c, name, color));
        v.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        v.setLayoutParams(new LinearLayout.LayoutParams(Ui.dp(c, sizeDp), Ui.dp(c, sizeDp)));
        return v;
    }

    /** A rounded pill: text on a fill */
    static TextView pill(Context c, CharSequence s, int fill, int textColor, float sp) {
        TextView v = Ui.text(c, s, sp, R.color.bn_text, 700);
        v.setTextColor(textColor);
        v.setSingleLine(true);
        v.setIncludeFontPadding(false);
        v.setGravity(Gravity.CENTER);
        v.setBackground(Ui.round(fill, Ui.dp(c, 999), 0, 0));
        v.setPadding(Ui.dp(c, 8), Ui.dp(c, 3), Ui.dp(c, 8), Ui.dp(c, 3));
        return v;
    }

    private static TextView versionChip(Context c, String v) {
        TextView t = Ui.text(c, v, 12, R.color.bn_text_2, 700);
        t.setSingleLine(true);
        t.setIncludeFontPadding(false);
        t.setBackground(Ui.round(Ui.col(c, R.color.bn_tint), Ui.dp(c, 6), 0, 0));
        t.setPadding(Ui.dp(c, 7), Ui.dp(c, 3), Ui.dp(c, 7), Ui.dp(c, 3));
        t.setContentDescription(Lang.pick(c, "Version " + v, "Versión " + v, "Versão " + v));
        return t;
    }

    /** A row whose children wrap to the next line when they do not fit (the chips of a change on the Fold's cover screen) */
    static final class Flow extends ViewGroup {
        private final int gap;
        Flow(Context c, int gapDp) { super(c); gap = Ui.dp(c, gapDp); }

        @Override protected void onMeasure(int ws, int hs) {
            int max = MeasureSpec.getSize(ws) - getPaddingLeft() - getPaddingRight();
            if (MeasureSpec.getMode(ws) == MeasureSpec.UNSPECIFIED) max = Integer.MAX_VALUE;
            int x = 0, y = 0, line = 0, widest = 0;
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                if (v.getVisibility() == GONE) continue;
                measureChild(v, MeasureSpec.makeMeasureSpec(Math.max(0, max), MeasureSpec.AT_MOST), MeasureSpec.UNSPECIFIED);
                int w = v.getMeasuredWidth(), h = v.getMeasuredHeight();
                if (x > 0 && x + w > max) { y += line + gap; x = 0; line = 0; }
                x += w + gap;
                line = Math.max(line, h);
                widest = Math.max(widest, x - gap);
            }
            int width = MeasureSpec.getMode(ws) == MeasureSpec.EXACTLY ? MeasureSpec.getSize(ws) : widest + getPaddingLeft() + getPaddingRight();
            setMeasuredDimension(width, y + line + getPaddingTop() + getPaddingBottom());
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int max = r - l - getPaddingLeft() - getPaddingRight();
            int x = 0, y = 0, line = 0;
            boolean rtl = getLayoutDirection() == LAYOUT_DIRECTION_RTL;
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                if (v.getVisibility() == GONE) continue;
                int w = v.getMeasuredWidth(), h = v.getMeasuredHeight();
                if (x > 0 && x + w > max) { y += line + gap; x = 0; line = 0; }
                line = Math.max(line, h);
                int left = rtl ? getPaddingLeft() + max - x - w : getPaddingLeft() + x;
                v.layout(left, getPaddingTop() + y, left + w, getPaddingTop() + y + h);
                x += w + gap;
            }
        }
    }

    /** An expandable row tells TalkBack whether it is open, and offers Expand / Collapse */
    private static void expandable(View row, boolean[] open, CharSequence spoken, String rest) {
        row.setContentDescription(spoken);
        row.setAccessibilityDelegate(new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View host, AccessibilityNodeInfo info) {
                super.onInitializeAccessibilityNodeInfo(host, info);
                info.setContentDescription(open[0] && rest != null && !rest.isEmpty() ? spoken + ". " + rest : spoken);   // opened: its text too (the row reads as one)
                info.addAction(open[0] ? AccessibilityNodeInfo.AccessibilityAction.ACTION_COLLAPSE : AccessibilityNodeInfo.AccessibilityAction.ACTION_EXPAND);
                if (Build.VERSION.SDK_INT >= 30) info.setStateDescription(Lang.pick(host.getContext(), open[0] ? "Expanded" : "Collapsed",
                        open[0] ? "Abierto" : "Cerrado", open[0] ? "Aberto" : "Fechado"));
            }
            @Override public boolean performAccessibilityAction(View host, int action, android.os.Bundle args) {
                if (action == AccessibilityNodeInfo.ACTION_EXPAND || action == AccessibilityNodeInfo.ACTION_COLLAPSE) { host.performClick(); return true; }
                return super.performAccessibilityAction(host, action, args);
            }
        });
    }

    private static void animate(ViewGroup root) {
        if (root == null) return;
        AutoTransition tr = new AutoTransition();
        tr.setDuration(180);
        TransitionManager.beginDelayedTransition(root, tr);
    }

    private static ViewGroup rootOf(View v) {
        View r = v.getRootView();
        return r instanceof ViewGroup ? (ViewGroup) r : null;
    }

    // ---- The page's card (design A) ----

    /**
     * The card for a game's page (GamePagePort, under About this game); null when the game has no history and no profile. report: the report form for this
     * game (FeedbackFlow), null where there is none
     */
    static View card(Activity a, String titleId, String name, String console, Runnable report) {
        List<HistoryStore.Entry> all = HistoryStore.of(a, titleId);
        LinearLayout col = new LinearLayout(a);
        col.setOrientation(LinearLayout.VERTICAL);
        LinearLayout card = Ui.card(a);
        card.setPadding(Ui.dp(a, 16), Ui.dp(a, 18), Ui.dp(a, 16), Ui.dp(a, 16));
        col.addView(card);

        LinearLayout head = Ui.row(a);
        head.addView(iconView(a, "history", Ui.col(a, R.color.bn_accent), 24));
        TextView title = Ui.text(a, t(a, "What has been worked on in this game"), 17, R.color.bn_text, 700);
        title.setAccessibilityHeading(true);
        LinearLayout.LayoutParams tl = Ui.weight();
        tl.setMarginStart(Ui.dp(a, 10));
        head.addView(title, tl);
        TextView count = pill(a, String.valueOf(all.size()), Ui.col(a, R.color.bn_accent), onAccent(a), 13);
        count.setContentDescription(changes(a, all.size()));
        LinearLayout.LayoutParams cl = Ui.wrap();
        cl.setMarginStart(Ui.dp(a, 8));
        head.addView(count, cl);
        card.addView(head);

        if (all.isEmpty()) {
            Ui.add(card, empty(a, report), 14);
        } else {
            LinearLayout line = new LinearLayout(a);
            line.setOrientation(LinearLayout.VERTICAL);
            int n = Math.min(3, all.size());
            for (int i = 0; i < n; i++) line.addView(timelineRow(a, all.get(i), i == n - 1, report));
            Ui.add(card, line, 14);
            android.widget.Button more = Ui.button(a, all.size() == 1 ? t(a, "See the change") : Lang.pick(a, "See all " + all.size() + " changes", "Ver los " + all.size() + " cambios", "Ver as " + all.size() + " mudanças"),
                    Ui.Kind.SOFT, v -> open(a, titleId, name, console, report));
            more.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.BUTTON, Ui.col(a, R.color.bn_tint), Ui.dp(a, 14), Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, 1)));
            Ui.add(card, more, 4, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(a, 48)));
        }

        if (report != null && !all.isEmpty()) {
            LinearLayout ask = Ui.card(a);
            ask.setOrientation(LinearLayout.HORIZONTAL);
            ask.setGravity(Gravity.CENTER_VERTICAL);
            ask.setPadding(Ui.dp(a, 16), Ui.dp(a, 12), Ui.dp(a, 12), Ui.dp(a, 12));
            ask.addView(iconView(a, "warning", 0xFFF2B54A, 24));
            TextView q = Ui.text(a, t(a, "Is something still happening in this game?"), 14, R.color.bn_text_2, 400);
            LinearLayout.LayoutParams ql = Ui.weight();
            ql.setMarginStart(Ui.dp(a, 12));
            ql.setMarginEnd(Ui.dp(a, 8));
            ask.addView(q, ql);
            ask.addView(accentButton(a, t(a, "Report it"), v -> report.run()));
            Ui.add(col, ask, 10);
        }
        return col;
    }

    /** The purple button (Report it): the accent with its dark text, 48 dp high */
    static TextView accentButton(Context c, CharSequence s, View.OnClickListener l) {
        TextView b = Ui.text(c, s, 14, R.color.bn_text, 700);
        b.setTextColor(onAccent(c));
        b.setGravity(Gravity.CENTER);
        b.setSingleLine(true);
        b.setMinHeight(Ui.dp(c, 48));
        b.setMinWidth(Ui.dp(c, 48));
        b.setPadding(Ui.dp(c, 14), 0, Ui.dp(c, 14), 0);
        b.setBackground(dev.peanuts.ui.ThemeParts.pressable(c, dev.peanuts.ui.ThemeParts.Part.BUTTON, Ui.col(c, R.color.bn_accent), Ui.dp(c, 12), 0, 0));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(dev.peanuts.ui.Feel.button(l));
        b.setAccessibilityDelegate(buttonRole());
        return b;
    }

    /** An outlined button (See reports) */
    static TextView outlineButton(Context c, CharSequence s, View.OnClickListener l) {
        TextView b = Ui.text(c, s, 13, R.color.bn_text, 600);
        b.setGravity(Gravity.CENTER);
        b.setSingleLine(true);
        b.setMinHeight(Ui.dp(c, 48));
        b.setPadding(Ui.dp(c, 12), 0, Ui.dp(c, 12), 0);
        b.setBackground(dev.peanuts.ui.ThemeParts.pressable(c, dev.peanuts.ui.ThemeParts.Part.BUTTON, Color.TRANSPARENT, Ui.dp(c, 10), Ui.col(c, R.color.bn_card_stroke), Ui.dp(c, 1)));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(dev.peanuts.ui.Feel.button(l));
        b.setAccessibilityDelegate(buttonRole());
        return b;
    }

    private static View.AccessibilityDelegate buttonRole() {
        return new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View host, AccessibilityNodeInfo info) {
                super.onInitializeAccessibilityNodeInfo(host, info);
                info.setClassName(android.widget.Button.class.getName());
            }
        };
    }

    /** One change on the card's timeline: the kind's circle and the line down, then the chips and the title; a tap opens the text */
    private static View timelineRow(Activity a, HistoryStore.Entry e, boolean last, Runnable report) {
        LinearLayout row = Ui.row(a);
        row.setGravity(Gravity.TOP);
        LinearLayout rail = new LinearLayout(a);
        rail.setOrientation(LinearLayout.VERTICAL);
        rail.setGravity(Gravity.CENTER_HORIZONTAL);
        FrameLayout dot = new FrameLayout(a);
        GradientDrawable circle = new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);
        circle.setColor(kindColor(e.kind));
        dot.setBackground(circle);
        ImageView k = new ImageView(a);
        k.setImageDrawable(icon(a, kindIcon(e.kind), INK));
        k.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        dot.addView(k, new FrameLayout.LayoutParams(Ui.dp(a, 16), Ui.dp(a, 16), Gravity.CENTER));
        rail.addView(dot, new LinearLayout.LayoutParams(Ui.dp(a, 28), Ui.dp(a, 28)));
        View stem = new View(a);
        stem.setBackgroundColor(Ui.col(a, R.color.bn_card_stroke));
        stem.setVisibility(last ? View.INVISIBLE : View.VISIBLE);
        rail.addView(stem, new LinearLayout.LayoutParams(Ui.dp(a, 2), 0, 1));
        row.addView(rail, new LinearLayout.LayoutParams(Ui.dp(a, 28), ViewGroup.LayoutParams.MATCH_PARENT));

        LinearLayout body = new LinearLayout(a);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(0, Ui.dp(a, 2), 0, Ui.dp(a, last ? 8 : 16));
        body.setMinimumHeight(Ui.dp(a, 48));
        Flow chips = new Flow(a, 6);
        chips.addView(versionChip(a, e.version));
        TextView kd = Ui.text(a, kindLabel(a, e.kind) + " \u00B7 " + date(a, e.date), 12, R.color.bn_text_2, 400);
        kd.setSingleLine(true);
        chips.addView(kd);
        chips.addView(pill(a, statusLabel(a, e.status), statusColor(e.status), INK, 11));
        body.addView(chips);
        String[] tb = HistoryStore.split(text(a, e));
        TextView title = Ui.text(a, tb[0], 15, R.color.bn_text, 600);
        Ui.add(body, title, 6);
        LinearLayout more = details(a, e, tb[1], report, false);
        more.setVisibility(View.GONE);
        Ui.add(body, more, 6);

        LinearLayout.LayoutParams bl = Ui.weight();
        bl.setMarginStart(Ui.dp(a, 12));
        row.addView(body, bl);
        boolean[] open = {false};
        String spoken = kindLabel(a, e.kind) + ", " + statusLabel(a, e.status) + ", " + Lang.pick(a, "version ", "versión ", "versão ") + e.version + ". " + tb[0];
        body.setClickable(true);
        body.setFocusable(true);
        body.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, Color.TRANSPARENT, Ui.dp(a, 10), 0, 0));
        expandable(body, open, spoken, tb[1]);
        body.setOnClickListener(v -> {
            animate(rootOf(v));
            open[0] = !open[0];
            more.setVisibility(open[0] ? View.VISIBLE : View.GONE);
            v.sendAccessibilityEvent(android.view.accessibility.AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED);
        });
        return row;
    }

    /** What an opened change shows: the rest of its text, the phones and driver it is about, then its reports and (list) Still happening? Report it */
    private static LinearLayout details(Activity a, HistoryStore.Entry e, String rest, Runnable report, boolean list) {
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        if (!rest.isEmpty()) box.addView(Ui.text(a, rest, 14, R.color.bn_text_2, 400));
        List<String> facts = new ArrayList<>();
        if (!e.tiers.isEmpty() && !e.tiers.contains(HistoryStore.ALL)) {
            List<String> ts = new ArrayList<>();
            for (String x : e.tiers) ts.add(tierLabel(a, x));
            facts.add(Lang.pick(a, "Phones: ", "Teléfonos: ", "Celulares: ") + TextUtils.join(", ", ts));
        }
        if (e.driver != null) facts.add(Lang.pick(a, "Driver: ", "Driver: ", "Driver: ") + e.driver);
        if (e.rebuild) facts.add(t(a, "You have to build the game again."));
        if (!facts.isEmpty()) Ui.add(box, Ui.text(a, TextUtils.join("\n", facts), 13, R.color.bn_text_2, 600), 6);
        Flow buttons = new Flow(a, 8);
        for (int n : e.reports) {
            String label = Lang.pick(a, "See report #" + n, "Ver reporte #" + n, "Ver reporte #" + n);
            View b = list ? outlineButton(a, label, v -> FeedbackFlow.openLink(a, HistoryStore.REPORTS + n)) : link(a, label, v -> FeedbackFlow.openLink(a, HistoryStore.REPORTS + n));
            buttons.addView(b);
        }
        if (list && report != null) buttons.addView(accentButton(a, t(a, "Still happening? Report it"), v -> report.run()));
        if (buttons.getChildCount() > 0) Ui.add(box, buttons, 8);
        return box;
    }

    /** A link in the accent (the card's "See report #61"), 48 dp high */
    private static TextView link(Context c, CharSequence s, View.OnClickListener l) {
        TextView b = Ui.text(c, s, 13, R.color.bn_accent, 700);
        b.setGravity(Gravity.CENTER_VERTICAL);
        b.setMinHeight(Ui.dp(c, 48));
        b.setPadding(0, 0, Ui.dp(c, 8), 0);
        b.setClickable(true);
        b.setFocusable(true);
        b.setBackground(dev.peanuts.ui.ThemeParts.pressable(c, dev.peanuts.ui.ThemeParts.Part.ROW, Color.TRANSPARENT, Ui.dp(c, 8), 0, 0));
        b.setOnClickListener(l);
        b.setAccessibilityDelegate(buttonRole());
        return b;
    }

    /** No change yet: the history icon, the words, and Report it */
    private static View empty(Activity a, Runnable report) {
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER_HORIZONTAL);
        box.setPadding(Ui.dp(a, 8), Ui.dp(a, 12), Ui.dp(a, 8), Ui.dp(a, 4));
        box.addView(iconView(a, "history", Ui.col(a, R.color.bn_text_2), 40));
        TextView w = Ui.text(a, t(a, "No changes for this game yet. Did you find a problem? Report it"), 14, R.color.bn_text_2, 400);
        w.setGravity(Gravity.CENTER);
        Ui.add(box, w, 10);
        if (report != null) Ui.add(box, accentButton(a, t(a, "Report it"), v -> report.run()), 12, Ui.wrap());
        return box;
    }

    // ---- The page header's badge ----

    /** "Improved in 1.5.5" (and how many changes) when the newest version changed this game; it opens the full list. Null otherwise */
    static View badge(Activity a, String titleId, String name, String console, Runnable report) {
        List<HistoryStore.Entry> now = HistoryStore.inNewest(a, titleId);
        if (now.isEmpty()) return null;
        String v = now.get(0).version;
        boolean onlyNew = true;
        for (HistoryStore.Entry e : now) if (!HistoryStore.NEW.equals(e.kind)) onlyNew = false;
        String words = onlyNew ? Lang.pick(a, "New in " + v, "Nuevo en " + v, "Novo na " + v) : Lang.pick(a, "Improved in " + v, "Mejorado en " + v, "Melhorado na " + v);
        LinearLayout pill = Ui.row(a);
        pill.setBackground(Ui.round(CYAN, Ui.dp(a, 999), 0, 0));
        pill.setPadding(Ui.dp(a, 8), Ui.dp(a, 4), Ui.dp(a, 10), Ui.dp(a, 4));
        ImageView i = iconView(a, "history", ON_CYAN, 14);
        pill.addView(i);
        TextView t = Ui.text(a, now.size() > 1 ? words + " \u00B7 " + now.size() : words, 12, R.color.bn_text, 700);
        t.setTextColor(ON_CYAN);
        t.setSingleLine(true);
        LinearLayout.LayoutParams lp = Ui.wrap();
        lp.setMarginStart(Ui.dp(a, 5));
        pill.addView(t, lp);
        FrameLayout hit = new FrameLayout(a);   // 48 dp to touch, the pill as drawn
        hit.setMinimumHeight(Ui.dp(a, 48));
        hit.addView(pill, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER_VERTICAL | Gravity.START));
        hit.setClickable(true);
        hit.setFocusable(true);
        hit.setContentDescription(words + ", " + changes(a, now.size())
                + ". " + t(a, "Opens what has been worked on in this game"));
        hit.setAccessibilityDelegate(buttonRole());
        hit.setOnClickListener(dev.peanuts.ui.Feel.button(x -> open(a, titleId, name, console, report)));
        return hit;
    }

    // ---- The full list (design C) ----

    private static final class State {
        String kind;        // null: All
        String status;      // null: every status
        boolean mine;
        String query = "";
        final java.util.Set<String> opened = new java.util.HashSet<>();
    }

    /** The full list of a game's changes, a page of its own over the app */
    static void open(Activity a, String titleId, String name, String console, Runnable report) {
        List<HistoryStore.Entry> all = HistoryStore.of(a, titleId);
        Dialog d = new Dialog(a, android.R.style.Theme_DeviceDefault_NoActionBar);
        Window w = d.getWindow();
        FrameLayout frame = new FrameLayout(a);
        frame.setBackgroundColor(Ui.col(a, R.color.bn_bg));
        frame.setOnApplyWindowInsetsListener((v, in) -> {   // 3DECKER-NX: clear of the status bar, the navigation bar and a cutout (landscape too)
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets i = in.getInsets(android.view.WindowInsets.Type.systemBars() | android.view.WindowInsets.Type.displayCutout());
                v.setPadding(i.left, i.top, i.right, i.bottom);
            } else v.setPadding(in.getSystemWindowInsetLeft(), in.getSystemWindowInsetTop(), in.getSystemWindowInsetRight(), in.getSystemWindowInsetBottom());
            return in;
        });
        ScrollView scroll = new ScrollView(a);
        scroll.setFillViewport(true);
        Capped centre = new Capped(a, 720);
        LinearLayout page = new LinearLayout(a);
        page.setOrientation(LinearLayout.VERTICAL);
        int gutter = Ui.dp(a, a.getResources().getConfiguration().screenWidthDp < 360 ? 12 : 16);
        page.setPadding(gutter, Ui.dp(a, 8), gutter, Ui.dp(a, 24));
        centre.addView(page, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        scroll.addView(centre);
        frame.addView(scroll, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // the version header that stays at the top while its group scrolls
        TextView sticky = sectionHeader(a, "");
        sticky.setVisibility(View.GONE);
        sticky.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);   // the list's own header says it
        sticky.setPadding(gutter + Ui.dp(a, 4), Ui.dp(a, 8), gutter, Ui.dp(a, 6));
        Capped stickyBox = new Capped(a, 720);
        stickyBox.addView(sticky, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        frame.addView(stickyBox, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP));

        LinearLayout top = Ui.row(a);
        top.setMinimumHeight(Ui.dp(a, 56));
        top.addView(Ui.back(a, v -> d.dismiss()));
        LinearLayout heads = new LinearLayout(a);
        heads.setOrientation(LinearLayout.VERTICAL);
        TextView h = Ui.text(a, t(a, "What has been worked on"), 20, R.color.bn_text, 700);
        h.setAccessibilityHeading(true);
        heads.addView(h);
        String sub = (name == null ? "" : name + " \u00B7 ") + (console == null || console.isEmpty() ? "" : console + " \u00B7 ")
                + changes(a, all.size());
        TextView s = Ui.text(a, sub, 13, R.color.bn_text_2, 400);
        heads.addView(s);
        LinearLayout.LayoutParams hl = Ui.weight();
        hl.setMarginStart(Ui.dp(a, 12));
        top.addView(heads, hl);
        page.addView(top);

        State st = new State();
        LinearLayout controls = new LinearLayout(a);
        controls.setOrientation(LinearLayout.VERTICAL);
        LinearLayout list = new LinearLayout(a);
        list.setOrientation(LinearLayout.VERTICAL);
        List<View> headers = new ArrayList<>();
        Runnable[] draw = new Runnable[1];

        if (!all.isEmpty()) {
            EditText find = new EditText(a);
            find.setHint(t(a, "Search the changes (water, crash, fps…)"));
            find.setSingleLine(true);
            find.setTextSize(15);
            find.setTextColor(Ui.col(a, R.color.bn_text));
            find.setHintTextColor(Ui.col(a, R.color.bn_text_2));
            find.setMinHeight(Ui.dp(a, 48));
            find.setBackground(Ui.round(Ui.col(a, R.color.bn_card), Ui.dp(a, 14), Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, 1)));
            find.setPadding(Ui.dp(a, 14), 0, Ui.dp(a, 14), 0);
            Drawable lens = icon(a, "search", Ui.col(a, R.color.bn_text_2));
            if (lens != null) {
                lens.setBounds(0, 0, Ui.dp(a, 20), Ui.dp(a, 20));
                find.setCompoundDrawablesRelative(lens, null, null, null);
                find.setCompoundDrawablePadding(Ui.dp(a, 10));
            }
            find.addTextChangedListener(new TextWatcher() {
                @Override public void beforeTextChanged(CharSequence x, int i, int j, int k) {}
                @Override public void onTextChanged(CharSequence x, int i, int j, int k) {}
                @Override public void afterTextChanged(Editable x) { st.query = fold(x.toString().trim()); draw[0].run(); }
            });
            Ui.add(page, find, 8);
            Ui.add(page, controls, 12);
        }
        Ui.add(page, list, 14);

        String tier = HistoryStore.phoneTier(a);
        draw[0] = () -> {
            controls.removeAllViews();
            list.removeAllViews();
            headers.clear();
            if (all.isEmpty()) {
                LinearLayout c = Ui.card(a);
                c.addView(empty(a, report == null ? null : () -> { d.dismiss(); report.run(); }));
                list.addView(c);
                return;
            }
            List<HistoryStore.Entry> pool = new ArrayList<>();
            for (HistoryStore.Entry e : all) if ((!st.mine || e.forTier(tier)) && matches(a, e, st.query)) pool.add(e);
            controls.addView(tabs(a, all, pool, st, draw[0]));
            Ui.add(controls, statusChips(a, pool, st, draw[0]), 8);
            if (tier != null) Ui.add(controls, mineRow(a, tier, st, draw[0]), 8);
            Map<String, List<HistoryStore.Entry>> groups = new LinkedHashMap<>();
            for (HistoryStore.Entry e : pool) {
                if (st.kind != null && !st.kind.equals(e.kind)) continue;
                if (st.status != null && !st.status.equals(e.status)) continue;
                groups.computeIfAbsent(e.version, k -> new ArrayList<>()).add(e);
            }
            if (groups.isEmpty()) {
                LinearLayout c = Ui.card(a);
                c.setGravity(Gravity.CENTER_HORIZONTAL);
                TextView none = Ui.text(a, t(a, st.mine ? "Nothing of this kind for your phone yet." : "Nothing of this kind yet."), 14, R.color.bn_text_2, 400);
                none.setGravity(Gravity.CENTER);
                c.addView(none);
                list.addView(c);
                return;
            }
            boolean first = true;
            for (Map.Entry<String, List<HistoryStore.Entry>> g : groups.entrySet()) {
                HistoryStore.Entry e0 = g.getValue().get(0);
                TextView hd = sectionHeader(a, versionLine(a, e0));
                hd.setTag(versionLine(a, e0));
                Ui.add(list, hd, first ? 0 : 14);
                headers.add(hd);
                first = false;
                for (HistoryStore.Entry e : g.getValue()) Ui.add(list, accordion(a, e, st, report == null ? null : () -> { d.dismiss(); report.run(); }), 8);
            }
            scroll.post(() -> stick(scroll, list, headers, sticky));
        };
        draw[0].run();
        scroll.setOnScrollChangeListener((v, x, y, ox, oy) -> stick(scroll, list, headers, sticky));

        d.setContentView(frame);
        dev.peanuts.ui.FieldKeyboard.attach(w, frame);
        if (w != null) {
            w.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
            w.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(Ui.col(a, R.color.bn_bg)));
            w.setStatusBarColor(Ui.col(a, R.color.bn_bg));
            w.setNavigationBarColor(Ui.col(a, R.color.bn_bg));
            w.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE | android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN);
        }
        d.show();
        Lang.watch(w);
    }

    /** "Version 1.5.5 · 20 Dec 2026" */
    private static String versionLine(Context c, HistoryStore.Entry e) {
        return Lang.pick(c, "Version ", "Versión ", "Versão ") + e.version + " \u00B7 " + date(c, e.date);
    }

    private static TextView sectionHeader(Context c, String s) {
        TextView t = Ui.text(c, s, 13, R.color.bn_text_2, 700);
        t.setAllCaps(false);
        t.setAccessibilityHeading(true);
        t.setBackgroundColor(Ui.col(c, R.color.bn_bg));
        t.setPadding(Ui.dp(c, 4), Ui.dp(c, 8), Ui.dp(c, 4), Ui.dp(c, 6));
        return t;
    }

    /** The sticky header: the last version header that scrolled above the top takes its words; hidden while the first one still shows */
    private static void stick(ScrollView scroll, LinearLayout list, List<View> headers, TextView sticky) {
        if (headers.isEmpty()) { sticky.setVisibility(View.GONE); return; }
        int y = scroll.getScrollY();
        int[] at = new int[2], sc = new int[2];
        scroll.getLocationInWindow(sc);
        View current = null;
        for (View h : headers) {
            h.getLocationInWindow(at);
            if (at[1] - sc[1] <= 0) current = h;
        }
        if (current == null || y == 0) { sticky.setVisibility(View.GONE); return; }
        sticky.setText((String) current.getTag());
        sticky.setVisibility(View.VISIBLE);
    }

    private static boolean matches(Context c, HistoryStore.Entry e, String q) {
        if (q.isEmpty()) return true;
        return fold(text(c, e) + " " + kindLabel(c, e.kind) + " " + statusLabel(c, e.status) + " " + e.version + " " + e.reports).contains(q);
    }

    static String fold(String s) { return Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT); }

    /** The kind tabs (design C): All, Fixes, Speed, Graphics, Crashes, and Sound and Controls when the game has some; equal widths when five fit */
    private static View tabs(Activity a, List<HistoryStore.Entry> all, List<HistoryStore.Entry> pool, State st, Runnable redraw) {
        List<String> kinds = new ArrayList<>(java.util.Arrays.asList(null, HistoryStore.FIX, HistoryStore.PERF, HistoryStore.GFX, HistoryStore.STABILITY));
        for (String extra : new String[] {HistoryStore.SOUND, HistoryStore.CONTROLS})
            for (HistoryStore.Entry e : all) if (extra.equals(e.kind)) { kinds.add(extra); break; }
        LinearLayout row = new LinearLayout(a);
        row.setOrientation(LinearLayout.HORIZONTAL);
        int p = Ui.dp(a, 6);
        row.setPadding(p, p, p, p);
        boolean scrolls = kinds.size() > 5;
        for (String k : kinds) {
            int n = 0;
            for (HistoryStore.Entry e : pool) if (k == null || k.equals(e.kind)) n++;
            boolean on = k == null ? st.kind == null : k.equals(st.kind);
            int fg = on ? onAccent(a) : Ui.col(a, R.color.bn_text_2);
            LinearLayout tab = new LinearLayout(a);
            tab.setOrientation(LinearLayout.VERTICAL);
            tab.setGravity(Gravity.CENTER);
            tab.setMinimumHeight(Ui.dp(a, 64));
            tab.setPadding(Ui.dp(a, 2), Ui.dp(a, 6), Ui.dp(a, 2), Ui.dp(a, 6));
            tab.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, on ? Ui.col(a, R.color.bn_accent) : Color.TRANSPARENT, Ui.dp(a, 14), 0, 0));
            tab.addView(iconView(a, k == null ? "list" : kindIcon(k), fg, 22));
            TextView l = Ui.text(a, tabLabel(a, k), 11, R.color.bn_text, 600);
            l.setTextColor(fg);
            l.setSingleLine(true);
            l.setEllipsize(TextUtils.TruncateAt.END);
            Ui.add(tab, l, 4, Ui.wrap());
            TextView c = Ui.text(a, String.valueOf(n), 11, R.color.bn_text, 700);
            c.setTextColor(fg);
            tab.addView(c, Ui.wrap());
            tab.setClickable(true);
            tab.setFocusable(true);
            tab.setSelected(on);
            tab.setContentDescription(tabLabel(a, k) + ", " + changes(a, n)
                    + (on ? ", " + Lang.pick(a, "selected", "seleccionada", "selecionada") : ""));
            tab.setAccessibilityDelegate(new View.AccessibilityDelegate() {
                @Override public void onInitializeAccessibilityNodeInfo(View host, AccessibilityNodeInfo info) {
                    super.onInitializeAccessibilityNodeInfo(host, info);
                    info.setClassName("android.widget.TabWidget");
                    info.setSelected(on);
                }
            });
            tab.setOnClickListener(v -> { if (!on) { st.kind = k; st.opened.clear(); redraw.run(); } });
            LinearLayout.LayoutParams tl = scrolls ? new LinearLayout.LayoutParams(Ui.dp(a, 72), ViewGroup.LayoutParams.WRAP_CONTENT) : Ui.weight();
            if (row.getChildCount() > 0) tl.setMarginStart(Ui.dp(a, 6));
            row.addView(tab, tl);
        }
        View out = row;
        if (scrolls) {
            HorizontalScrollView hs = new HorizontalScrollView(a);
            hs.setHorizontalScrollBarEnabled(false);
            hs.addView(row);
            out = hs;
        }
        out.setBackground(Ui.round(Ui.col(a, R.color.bn_card), Ui.dp(a, 18), 0, 0));
        return out;
    }

    /** The status chips: every status, then each one the list has */
    private static View statusChips(Activity a, List<HistoryStore.Entry> pool, State st, Runnable redraw) {
        HorizontalScrollView hs = new HorizontalScrollView(a);
        hs.setHorizontalScrollBarEnabled(false);
        LinearLayout row = Ui.row(a);
        String[] all = {null, HistoryStore.FIXED, HistoryStore.IMPROVED, HistoryStore.TESTING, HistoryStore.KNOWN};
        for (String s : all) {
            int n = 0;
            for (HistoryStore.Entry e : pool) if (s == null || s.equals(e.status)) n++;
            if (s != null && n == 0 && !s.equals(st.status)) continue;
            boolean on = s == null ? st.status == null : s.equals(st.status);
            String label = s == null ? Lang.pick(a, "Every status", "Todos los estados", "Todos os status") : statusLabel(a, s);
            TextView chip = Ui.text(a, label, 13, R.color.bn_text, 600);
            chip.setSingleLine(true);
            chip.setGravity(Gravity.CENTER_VERTICAL);
            chip.setMinHeight(Ui.dp(a, 48));
            int fill = on ? (s == null ? Ui.col(a, R.color.bn_accent) : statusColor(s)) : Color.TRANSPARENT;
            chip.setTextColor(on ? INK : Ui.col(a, R.color.bn_text));
            GradientDrawable g = Ui.round(fill, Ui.dp(a, 999), on ? 0 : Ui.col(a, R.color.bn_card_stroke), on ? 0 : Ui.dp(a, 1));
            android.graphics.drawable.InsetDrawable inset = new android.graphics.drawable.InsetDrawable(g, 0, Ui.dp(a, 6), 0, Ui.dp(a, 6));   // 36 dp drawn, 48 dp to touch
            chip.setBackground(inset);
            chip.setPadding(Ui.dp(a, 14), 0, Ui.dp(a, 14), 0);
            if (s != null && !on) {
                GradientDrawable dot = new GradientDrawable();
                dot.setShape(GradientDrawable.OVAL);
                dot.setColor(statusColor(s));
                dot.setSize(Ui.dp(a, 8), Ui.dp(a, 8));
                chip.setCompoundDrawablesRelativeWithIntrinsicBounds(dot, null, null, null);
                chip.setCompoundDrawablePadding(Ui.dp(a, 8));
            }
            chip.setClickable(true);
            chip.setFocusable(true);
            chip.setContentDescription(label + (on ? ", " + Lang.pick(a, "selected", "seleccionado", "selecionado") : ""));
            chip.setAccessibilityDelegate(buttonRole());
            chip.setOnClickListener(v -> { st.status = s; st.opened.clear(); redraw.run(); });
            LinearLayout.LayoutParams lp = Ui.wrap();
            if (row.getChildCount() > 0) lp.setMarginStart(Ui.dp(a, 8));
            row.addView(chip, lp);
        }
        hs.addView(row);
        return hs;
    }

    /** "Only what affects my phone (high end)": the phone icon and a switch, cyan when on */
    private static View mineRow(Activity a, String tier, State st, Runnable redraw) {
        LinearLayout r = Ui.row(a);
        r.setMinimumHeight(Ui.dp(a, 52));
        r.setPadding(Ui.dp(a, 14), 0, Ui.dp(a, 14), 0);
        r.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, Ui.col(a, R.color.bn_card), Ui.dp(a, 14), Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, 1)));
        r.addView(iconView(a, "phone", CYAN, 22));
        String words = Lang.pick(a, "Only what affects my phone (" + tierLabel(a, tier) + ")", "Solo lo que afecta a mi teléfono (" + tierLabel(a, tier) + ")",
                "Só o que afeta meu celular (" + tierLabel(a, tier) + ")");
        TextView l = Ui.text(a, words, 14, R.color.bn_text, 600);
        LinearLayout.LayoutParams ll = Ui.weight();
        ll.setMarginStart(Ui.dp(a, 12));
        ll.setMarginEnd(Ui.dp(a, 10));
        r.addView(l, ll);
        FrameLayout track = new FrameLayout(a);
        track.setBackground(Ui.round(st.mine ? CYAN : Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, 999), 0, 0));
        track.setPadding(Ui.dp(a, 3), Ui.dp(a, 3), Ui.dp(a, 3), Ui.dp(a, 3));
        View knob = new View(a);
        GradientDrawable k = new GradientDrawable();
        k.setShape(GradientDrawable.OVAL);
        k.setColor(Color.WHITE);
        knob.setBackground(k);
        track.addView(knob, new FrameLayout.LayoutParams(Ui.dp(a, 20), Ui.dp(a, 20), (st.mine ? Gravity.END : Gravity.START) | Gravity.CENTER_VERTICAL));
        track.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        r.addView(track, new LinearLayout.LayoutParams(Ui.dp(a, 44), Ui.dp(a, 26)));
        r.setClickable(true);
        r.setFocusable(true);
        r.setContentDescription(words);
        r.setAccessibilityDelegate(new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View host, AccessibilityNodeInfo info) {
                super.onInitializeAccessibilityNodeInfo(host, info);
                info.setClassName(android.widget.Switch.class.getName());
                info.setCheckable(true);
                info.setChecked(st.mine);
            }
        });
        r.setOnClickListener(v -> { st.mine = !st.mine; st.opened.clear(); redraw.run(); });
        return r;
    }

    /** One change in the full list: the status dot, its title, "status · version X", the chevron; a tap opens its text and its buttons in place */
    private static View accordion(Activity a, HistoryStore.Entry e, State st, Runnable report) {
        LinearLayout card = new LinearLayout(a);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(Ui.round(Ui.col(a, R.color.bn_card), Ui.dp(a, 16), Ui.col(a, R.color.bn_card_stroke), Ui.dp(a, 1)));
        LinearLayout head = Ui.row(a);
        head.setMinimumHeight(Ui.dp(a, 56));
        head.setPadding(Ui.dp(a, 14), Ui.dp(a, 12), Ui.dp(a, 10), Ui.dp(a, 12));
        head.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, Color.TRANSPARENT, Ui.dp(a, 16), 0, 0));
        FrameLayout dot = new FrameLayout(a);
        GradientDrawable circle = new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);
        circle.setColor(kindColor(e.kind));
        dot.setBackground(circle);
        ImageView k = new ImageView(a);
        k.setImageDrawable(icon(a, kindIcon(e.kind), INK));
        dot.addView(k, new FrameLayout.LayoutParams(Ui.dp(a, 14), Ui.dp(a, 14), Gravity.CENTER));
        head.addView(dot, new LinearLayout.LayoutParams(Ui.dp(a, 26), Ui.dp(a, 26)));
        LinearLayout words = new LinearLayout(a);
        words.setOrientation(LinearLayout.VERTICAL);
        String[] tb = HistoryStore.split(text(a, e));
        words.addView(Ui.text(a, tb[0], 15, R.color.bn_text, 600));
        LinearLayout meta = Ui.row(a);
        View sdot = new View(a);
        GradientDrawable sd = new GradientDrawable();
        sd.setShape(GradientDrawable.OVAL);
        sd.setColor(statusColor(e.status));
        sdot.setBackground(sd);
        meta.addView(sdot, new LinearLayout.LayoutParams(Ui.dp(a, 10), Ui.dp(a, 10)));
        TextView m = Ui.text(a, statusLabel(a, e.status) + " \u00B7 " + kindLabel(a, e.kind) + " \u00B7 " + Lang.pick(a, "version ", "versión ", "versão ") + e.version,
                12, R.color.bn_text_2, 400);
        LinearLayout.LayoutParams ml = Ui.wrap();
        ml.setMarginStart(Ui.dp(a, 6));
        meta.addView(m, ml);
        Ui.add(words, meta, 4);
        LinearLayout.LayoutParams wl = Ui.weight();
        wl.setMarginStart(Ui.dp(a, 12));
        head.addView(words, wl);
        ImageView chev = new ImageView(a);
        chev.setImageDrawable(Ui.icon(a, R.drawable.ic_chevron, R.color.bn_text_2));
        chev.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        head.addView(chev, new LinearLayout.LayoutParams(Ui.dp(a, 24), Ui.dp(a, 24)));
        card.addView(head);
        LinearLayout more = details(a, e, tb[1], report, true);
        more.setPadding(Ui.dp(a, 52), 0, Ui.dp(a, 14), Ui.dp(a, 14));
        card.addView(more);
        boolean[] open = {st.opened.contains(e.id)};
        more.setVisibility(open[0] ? View.VISIBLE : View.GONE);
        chev.setRotation(open[0] ? -90 : 90);
        expandable(head, open, kindLabel(a, e.kind) + ", " + statusLabel(a, e.status) + ", " + Lang.pick(a, "version ", "versión ", "versão ") + e.version + ". " + tb[0], null);
        head.setClickable(true);
        head.setFocusable(true);
        head.setOnClickListener(v -> {
            animate(rootOf(v));
            open[0] = !open[0];
            if (open[0]) st.opened.add(e.id); else st.opened.remove(e.id);
            more.setVisibility(open[0] ? View.VISIBLE : View.GONE);
            chev.animate().rotation(open[0] ? -90 : 90).setDuration(180).start();
            v.sendAccessibilityEvent(android.view.accessibility.AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED);
        });
        return card;
    }

    // ---- ¿Funciona mi juego? ----

    /** A search result's line ("4 changes · latest: 1.5.5 Fix"), null without history */
    static String summary(Context c, String titleId) {
        List<HistoryStore.Entry> l = HistoryStore.of(c, titleId);
        if (l.isEmpty()) return null;
        HistoryStore.Entry e = l.get(0);
        return changes(c, l.size()) + " \u00B7 "
                + Lang.pick(c, "latest: ", "último: ", "último: ") + e.version + " " + kindLabel(c, e.kind);
    }

    /** The game's history texts, folded, for the search ("agua" finds Super Mario Galaxy) */
    static String searchable(Context c, String titleId) {
        StringBuilder b = new StringBuilder();
        for (HistoryStore.Entry e : HistoryStore.of(c, titleId)) b.append(' ').append(text(c, e));
        return fold(b.toString());
    }
}
