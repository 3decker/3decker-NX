# Help chat on the phone

Settings › Help › **Help chat** answers "how do I…" questions on the phone itself: a field, what players ask most under it, and for what is typed the three
answers that fit best. An answer is two or three sentences and a button that opens the row that sets it, in Settings or on a game's page. Settings' search and a
game page's search show the same answers in a group of their own. Nothing is sent, nothing typed is kept, and it works without internet. The row also leads to
the report, to **Ask the developer** and to the help page on the web.

| Part | What it is |
|---|---|
| `dev/peanuts/ui/HelpList.java` | The list (id, where it is set, question, answer) and the finder. Plain Java |
| `assets/3decker-nx/help_words.tsv` | The other ways players ask each question, in every language, without accents |
| `assets/3decker-nx/i18n/*.tsv` | The questions and answers in each language |
| `dev/peanuts/ui/HelpAsk.java` | The sheet, the answer and the way to its row |

## Add or change an answer

1. Write it in `HelpList.ALL`: a new id, the row of Settings (area `null`) or the area and row of a game's page, the question and the answer in English. Take the
   facts from the guides and the code; the answer names no place to get games, keys or BIOS, and promises nothing.
2. Add its line to `help_words.tsv`, at the same place in the order: short words and phrases, with the ones players really write.
3. Add the question and the answer to every language table.
4. Run `python peanuts/tests/test_help_list.py`. It fails for a row that no longer exists, a text missing in a table, or a question that no longer finds its answer.

When a setting is renamed or removed, the same test names the answers to change.

## How it finds

Small words ("how", "the", "como") do not count. A typed word matches a listed one when it is the same or its plural. A word that no answer lists
matches by its first letters or with one wrong letter (two in a long word).
A word that few answers have counts more, and a word of a phrase counts less than one listed alone: list `dock` alone, and `low battery` as a phrase. When too little
of the question is known, there is no answer: the sheet says so, names the closest topics as such, and offers the report and the developer. It does not guess.
