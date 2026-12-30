package dev.peanuts.ui;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * 3DECKER-NX: the people who support the project on Ko-fi and said yes to being named (Settings › About › Licenses). The asset is written by
 * tools/release/supporters.py from docs/supporters.txt, which checks the names: one on each line, plain text, nothing else about anyone. Empty: no card
 */
final class Supporters {
    static final String ASSET = "3decker-nx/supporters.txt";

    private Supporters() {}

    static List<String> read(InputStream in) throws IOException {
        List<String> names = new ArrayList<>();
        BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
        for (String l; (l = r.readLine()) != null; ) if (!l.trim().isEmpty()) names.add(l.trim());
        return names;
    }
}
