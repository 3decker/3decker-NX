package dev.nxnative.android;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;

/** 3DECKER-NX: a large file being written whose bytes never wait in memory more than {@link #STEP} at a time: every STEP bytes it waits until they are on the storage, so
 *  Android can take their memory back at any moment. A copy of many GB that did not left it full of pages waiting to be written, and Android closed the app
 *  (dm/peanuts/import/nx_behind.h). Plain Java: SteadyFileJvmTest runs it without a phone */
class SteadyFile extends FileOutputStream {
    static final long STEP = 64L << 20;
    private final long step;
    private long waiting;

    SteadyFile(File f) throws IOException { this(f, STEP); }
    SteadyFile(File f, long step) throws IOException { super(f); this.step = step; }

    @Override public void write(byte[] b, int off, int len) throws IOException {
        super.write(b, off, len);
        waiting += len;
        if (waiting >= step) { waiting = 0; stored(); }
    }
    @Override public void write(byte[] b) throws IOException { write(b, 0, b.length); }

    /** What was written, on the storage. A failure is the writer's: a later sync of this file does not give the same error again */
    void stored() throws IOException { getFD().sync(); }
}
