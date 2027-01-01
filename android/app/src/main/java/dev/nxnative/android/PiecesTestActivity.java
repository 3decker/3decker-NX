package dev.nxnative.android;
// 3DECKER-NX: new file. Only the test app opens it (HiddenConsoles.sheet): plain boxes to try the pieces on a phone, until the real screens are drawn

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.IOException;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;

import dev.peanuts.update.PieceStore;

public final class PiecesTestActivity extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!BuildConfig.NX_TEST) { finish(); return; }
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        int p = Ui.dp(this, 24);
        l.setPadding(p, 2 * p, p, 2 * p);
        ScrollView s = new ScrollView(this);
        s.addView(l);
        setContentView(s);
        TextView state = new TextView(this);
        l.addView(state);
        File dir = new File(getExternalFilesDir(null), "piezas");
        dir.mkdirs();
        boolean full = !PieceStore.inPieces(this);
        TreeSet<String> have = PieceStore.installed(this);
        String[] last = PieceStore.outcome(this);
        StringBuilder t = new StringBuilder(full ? "App completa" : "Base y piezas: " + (have.isEmpty() ? "ninguna" : String.join(", ", have)));
        t.append("\nPSP se puede usar: ").append(Psp.present() ? "sí" : "no");
        if (last != null) t.append("\nÚltimo cambio: se pidió [").append(last[0]).append("] y hay [").append(last[1]).append("], ").append(last[0].equals(last[1]) ? "bien" : "NO se hizo");
        Map<String, CheckBox> boxes = new TreeMap<>();
        try {
            for (dev.peanuts.update.PieceList.Piece x : PieceStore.index(dir, BuildConfig.VERSION_CODE).values()) {
                if (x.key.equals(PieceStore.BASE)) continue;
                CheckBox c = new CheckBox(this);
                c.setText(x.key + "  (" + UpdateSaves.size(x.size) + ")");
                c.setChecked(full || have.contains(x.key));
                boxes.put(x.key, c);
                l.addView(c);
            }
        } catch (IOException e) { t.append("\nFaltan las piezas en ").append(dir).append(": ").append(e.getMessage()); }
        t.append("\nBorrar una consola no borra sus partidas.");
        state.setText(t);
        Button go = new Button(this);
        go.setText(full ? "Pasar a base y piezas" : "Aplicar");
        go.setEnabled(!boxes.isEmpty());
        go.setOnClickListener(v -> {
            TreeSet<String> want = new TreeSet<>();
            for (Map.Entry<String, CheckBox> e : boxes.entrySet()) if (e.getValue().isChecked()) want.add(e.getKey());
            state.setText("Trabajando…");
            PieceStore.change(this, dir, want, r -> { if (!isDestroyed()) state.setText(r == null ? "Hecho, y la app sigue abierta" : r.why.title + "\n" + r.text + "\n" + r.detail); });
        });
        l.addView(go);
    }
}
