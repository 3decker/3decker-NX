---
name: translation-update
description: Add or fix Spanish and Portuguese (Brazil) translations of the 3decker-NX app — the es.tsv / pt.tsv tables, the Lang helpers, the untranslated-text check and the fixed terms. Use after adding or rewording user-visible text, or when asked to translate.
---

# Translation update

1. **Where:** `android/app/src/main/assets/i18n/es.tsv` and `pt.tsv` (English source text → translation, one row each). Code uses `Lang.any(c, "text")`, `Lang.format(c, "… {} …", values)` for text with numbers or names, `Lang.pick(c, en, es, pt)` only for short pieces built in code, `Lang.lang(c)` to branch.
2. **Never build sentences by concatenation**: one `Lang.format` with placeholders, so each language can order the words.
3. **Fixed terms**: «preparar» / «preparar de nuevo» (not compilar) in Spanish, «preparar» in Portuguese; gama baja / media / alta; consola, mando, reporte; app names of other emulators are not written in user text.
4. **Check:** `python -I tools/i18n/check_untranslated.py --baseline tools/i18n/untranslated_baseline.tsv` must not report new texts. Only when a text was removed or translated on purpose: `--update`. Tests: `python -I peanuts/tests/test_check_untranslated.py` and `peanuts/tests/test_i18n_tables.py`.
5. Keep inclusive, simple language (short sentences, "tú" in Spanish, "você" in Portuguese).
6. Look at the screen in each language on the phone when a layout may not fit (`phone-test`).
