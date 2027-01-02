"""3DECKER-NX: puts the touch buttons' classes (azahar-2127.1.1-buttons.patch) into an azahar-3ds.aar that was built without that patch; nothing else changes.

    python buttons_aar.py <base .aar> <Azahar's src/android/app after the two compile tasks> <new .aar>

See "Only the touch buttons" in README.md. Stops when any other class of the compile differs from the base one's, but for those that carry the build's name or date.
"""
import copy
import hashlib
import io
import os
import sys
import zipfile

OVERLAY = "org/citra/citra_emu/overlay/"
CHANGED = {OVERLAY + n + ".class" for n in ("InputOverlay", "InputOverlay$Companion", "InputOverlayDrawableJoystick")}
ADDED = {OVERLAY + "OverlayPlaces.class"}
BUILD = {"org/citra/citra_emu/" + n + ".class" for n in ("BuildConfig", "fragments/AboutFragment", "fragments/GamesFragment", "ui/main/MainActivity")}   # version name, build date
ROOTS = ("build/tmp/kotlin-classes/release", "build/intermediates/javac/release/compileReleaseJavaWithJavac/classes")


def compiled(app):
    out = {}
    for root in (os.path.join(app, r) for r in ROOTS):
        for folder, _, files in os.walk(root):
            for f in files:
                path = os.path.join(folder, f)
                with open(path, "rb") as h:
                    out[os.path.relpath(path, root).replace("\\", "/")] = h.read()
    return out


def main(base, app, new):
    made = compiled(app)
    with zipfile.ZipFile(base) as aar:
        jar = zipfile.ZipFile(io.BytesIO(aar.read("classes.jar")))
        classes = {n: jar.read(n) for n in jar.namelist() if n.endswith(".class")}
        differ = {n for n in classes if made.get(n) != classes[n]}
        extra = {n for n in made if n.endswith(".class") and n not in classes}
        if differ - BUILD != CHANGED or extra != ADDED:
            sys.exit("not the base's sources plus the buttons: differ %s, added %s" % (sorted(differ - BUILD), sorted(extra)))
        put = {n: made[n] for n in made if n.startswith(OVERLAY) and n.endswith(".class")}
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as o:
            for i in jar.infolist():
                if i.filename not in put:
                    o.writestr(copy.copy(i), jar.read(i.filename))
            for n in sorted(put):
                o.writestr(zipfile.ZipInfo(n, (1980, 2, 1, 0, 0, 0)), put[n], zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(new, "w") as o:
            for i in aar.infolist():
                o.writestr(copy.copy(i), out.getvalue() if i.filename == "classes.jar" else aar.read(i.filename))
    print("%d classes of the base are the same; changed %d, added %d" % (len(classes) - len(differ), len(CHANGED), len(ADDED)))
    with open(new, "rb") as h:
        print(hashlib.sha256(h.read()).hexdigest())
    with zipfile.ZipFile(new) as z:   # by content: another Python may pack the same classes into other bytes
        q = zipfile.ZipFile(io.BytesIO(z.read("classes.jar")))
        for n in sorted(CHANGED | ADDED):
            print(hashlib.sha256(q.read(n)).hexdigest(), n)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
