package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: what a report says without typing. Most crash reports came with no text, and the first question back was always "when does it happen?" or "what do you
 * see?" (reports #362, #448, #465), so the report's sheet has that one question with answers to tap, and one to write. An answer is one more "key: value" line of the report, in English
 * whatever the app's language is; a report without it is as before. Also the lines for active cheats and mods (reports #405, #407, #408: five cheats on) and for a
 * recommended option the player has off (#362). No Android classes (JVM test).
 */
final class ReportHints {
    private ReportHints() {}

    /** answers: what the report says, in English (the tools and the older reports know these words); chips: the same answers as the sheet shows them, shorter */
    static final class Question {
        final String key, words; final String[] answers, chips;
        Question(String key, String words, String[] answers, String... chips) { this.key = key; this.words = words; this.answers = answers; this.chips = chips; }
    }

    private static String[] said(String... answers) { return answers; }

    static final Question WHEN = new Question("when_happened", "When does it happen?",
            said("Opening the game, before any picture", "On the title screen or the menus", "On a loading screen", "While playing", "In a cutscene or video"),
            "Opening the game", "In the menu", "On a loading screen", "While playing", "In a video");
    static final Question LOOKS = new Question("looks_wrong", "What do you see?",
            said("Black screen", "Flickering or flashing", "Characters or objects are missing", "Wrong colors or textures", "Lines, blocks or stripes", "The picture is cut or the wrong size"),
            "Black screen", "It flickers", "Things or characters are missing", "Wrong colors or textures", "Lines or blocks", "The picture is cut");
    static final Question SLOW = new Question("slow_when", "When does it run slowly?",
            said("All the time", "Only in some places", "Short stutters now and then", "After playing for a while, when the phone is hot", "After changing a setting"),
            "Always", "In some places", "Short stutters", "When it gets hot", "After changing a setting");
    static final Question SOUNDS = new Question("sounds_wrong", "What do you hear?",
            said("No sound at all", "It cuts out or crackles", "Some sounds or voices are missing", "It is late or too slow", "Noise or distorted sound"),
            "No sound at all", "It cuts out or crackles", "Voices or sounds are missing", "Late or slow", "Noise");
    static final Question STOPPED = new Question("prepare_stopped", "What happened?",
            said("It stopped with a message", "The app closed by itself", "It stayed at the same step for a long time", "I left the app or the screen turned off",
                    "The phone ran out of space", "The phone got very hot or turned off"),
            "A message came up", "The app closed", "It stayed at one step", "I left the app", "No space left", "It got very hot");

    /** The question of a kind of report, its answers to tap on the sheet; none for a game that works */
    static List<Question> questions(Feedback.Kind k) {
        if (k == Feedback.Kind.CRASH) return List.of(WHEN);
        if (k == Feedback.Kind.GRAPHICS) return List.of(LOOKS);
        if (k == Feedback.Kind.PERFORMANCE) return List.of(SLOW);
        if (k == Feedback.Kind.SOUND) return List.of(SOUNDS);
        if (k == Feedback.Kind.BUILD) return List.of(STOPPED);
        return List.of();
    }

    /** What to write for a kind of report, and an example for the empty box: the detail the developer had to ask for afterwards */
    static String[] write(Feedback.Kind k) {
        switch (k) {
            case CRASH: return said("What were you doing?", "For example: entering the second cave");
            case GRAPHICS: return said("Where does it look wrong?", "For example: in the village, looking at the sea");
            case PERFORMANCE: return said("In which part of the game?", "For example: in the market with many people");
            case SOUND: return said("At what moment?", "For example: in the videos");
            case BUILD: return said("What did the message say?", "For example: the update is missing");
            default: return said("Anything to tell? (optional)", "For example: at 1x it runs at 60 fps");
        }
    }

    /** The report with a line for each answer, in the questions' order; the same report when nothing was answered */
    static String with(String report, Feedback.Kind k, Map<String, String> answers) {
        StringBuilder s = new StringBuilder(report);
        for (Question q : questions(k)) { String v = answers.get(q.key); if (v != null) s.append('\n').append(q.key).append(": ").append(v); }
        return s.toString();
    }

    /** The version to offer before a report of a Prepare that stopped: the newer release the app already knows of (offered; null: none), else null. Only said on the
     *  sheet: the report does not carry it */
    static String newer(Feedback.Kind k, String offered) { return k == Feedback.Kind.BUILD && offered != null && !offered.isEmpty() ? offered : null; }

    /** The recommended options (the profile's fixes for this phone) that the player turned off */
    static List<Recommend.State> off(List<Recommend.State> states) {
        List<Recommend.State> out = new ArrayList<>();
        for (Recommend.State s : states)
            if (s.setting.startsWith(Recommend.OPTION) && s.own && Recommend.onOff(true).equals(s.recommended) && !s.recommended.equals(s.value)) out.add(s);
        return out;
    }

    /** Their names, "A, B"; "" for none */
    static String names(List<Recommend.State> off) {
        StringBuilder s = new StringBuilder();
        for (Recommend.State x : off) s.append(s.length() > 0 ? ", " : "").append(x.label);
        return s.toString();
    }

    /** The stopped-game notice's line about what was added to the game; null when nothing was */
    static String extras(int cheats, boolean mods) {
        if (cheats > 0 && mods) return "This game has cheats and mods on. Either can make it close: try one start without them (they stay installed).";
        if (cheats > 0) return "This game has cheats on. A cheat made for another version of the game, or several at once, can make it close: try one start without them (they stay installed).";
        return mods ? "This game has mods on. A mod made for another version of the game often makes it close: try one start without them (your mods stay installed)." : null;
    }

    static String extrasButton(int cheats, boolean mods) {
        return cheats > 0 && mods ? "Play without cheats or mods" : cheats > 0 ? "Play without cheats" : "Play without mods";
    }
}
