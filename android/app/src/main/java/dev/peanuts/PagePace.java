package dev.peanuts;

/**
 * 3DECKER-NX: when a companion's page (CompanionPage) looks for its next frame. It asked 33 ms after the last look had finished, so each look's own work came on top
 * and a page that moves with the game ran at about 28 frames a second on an AYN Thor (Peanuts Native issue #4052): now the looks keep their own beat, 30 a second, or
 * 60 with Settings › Screens › Smoother second screen. Pure Java, tested on the JVM (PagePaceJvmTest).
 */
final class PagePace {
    /** 60 looks a second: a companion made for 60 draws that often */
    static final long USUAL_US = 33_333, SMOOTH_US = 16_667;

    private final long stepUs;
    private long atUs = -1;

    PagePace(boolean smooth) { stepUs = smooth ? SMOOTH_US : USUAL_US; }

    /** The next look's time, for one that began at the time given before (milliseconds of one clock). Late looks are not made up for */
    long next(long nowMs) {
        long now = nowMs * 1000;
        if (atUs < 0 || now - atUs > 2 * stepUs) atUs = now;   // the first one, or the phone was busy: a new beat
        do atUs += stepUs; while (atUs <= now);
        return atUs / 1000;
    }
}
