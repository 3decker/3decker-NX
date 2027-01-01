`old.zip` and `new.zip` are small pieces of the 2.1.4 and 2.1.5 APKs (three native libraries of the app and a few game tables, in the same layout: libraries and `tools.zip` stored, the files in
`tools.zip` deflated). `update.patch` was made from them by `tools/release/make_patches.py make old.zip new.zip update.patch --bsdiff <folder>`, so the tests read a patch with
every kind of step also where bsdiff4 is not installed. Used by `SmallUpdateJvmTest` and `tools/release/test_make_patches.py`.
