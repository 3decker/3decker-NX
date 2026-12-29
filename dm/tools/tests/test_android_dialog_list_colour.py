"""Every theme of the app that sets its text colour also sets the ones Android's own widgets read instead of it: a dialog's list rows (select_dialog_*_material: textColorAlertDialogListItem)
and a field's hint (textColorHint). Android's Theme.Material.Light gives both near black, so a phone in light mode showed them unreadable on the
app's dark looks (a player's photo of Console language). Both launchers, day and night."""
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RES = {'app': ('android/app/src/main/res', 'android/app/src/peanuts/res'), 's2': ('s2/android/app/src/main/res',)}
ROW, HINT, TEXT, QUIET = ('android:' + n for n in ('textColorAlertDialogListItem', 'textColorHint', 'textColorPrimary', 'textColorSecondary'))


def styles(folders, night):
    """{style: (parent, {item: value})} as a phone reads them: the night folder over the day one, the overlay over main"""
    out = {}
    for values in ('values', 'values-night')[:2 if night else 1]:
        for f in folders:
            for x in sorted((REPO / f / values).glob('*.xml')):
                for s in ET.parse(x).getroot().iter('style'):
                    name, parent = s.get('name'), s.get('parent')
                    if parent is None and '.' in name:
                        parent = name.rsplit('.', 1)[0]
                    out[name] = (parent or '', {i.get('name'): (i.text or '').strip() for i in s.iter('item')})
    return out


def effective(all_, name):
    """A style's items with the app's own parents' under them, and the platform theme it ends on"""
    items, base = {}, name
    while base in all_:
        parent, own = all_[base]
        items = {**own, **items}
        base = parent.replace('@style/', '')
    return items, base


class DialogListColour(unittest.TestCase):
    def test_rows_and_hints_take_the_looks_colour(self):
        seen = set()
        for side, folders in RES.items():
            for night in (False, True):
                all_ = styles(folders, night)
                for name in all_:
                    items, base = effective(all_, name)
                    if TEXT not in items or 'Theme.' not in base:
                        continue
                    with self.subTest(side=side, night=night, style=name):
                        self.assertEqual(items.get(HINT), items[QUIET])
                        if '.Dialog' in base:
                            self.assertEqual(items.get(ROW), items[TEXT])
                    seen.add((side, night, name))
        for night in (False, True):
            for want in (('app', night, 'Theme.Banana'), ('app', night, 'Theme.Banana.Dialog'), ('app', night, 'PeanutsParts.Dialog'), ('app', night, 'PeanutsParts.DialogStill'),
                         ('s2', night, 'Theme.Banana.Dialog'), ('s2', night, 'Theme.Banana.SetupDialog'), ('s2', night, 'Theme.Asterwake.GameDialog')):
                self.assertIn(want, seen)

    def test_every_look_reaches_them(self):
        """bn_text and bn_text_2 read the chosen look's attributes, day and night, and every look sets those"""
        app = REPO / RES['app'][1]
        for folder in ('color', 'color-night'):
            for name, attr in (('bn_text', 'pnText'), ('bn_text_2', 'pnText2')):
                self.assertIn('"?attr/%s"' % attr, (app / folder / (name + '.xml')).read_text(encoding='utf-8'))
        looks = {n: i for n, (p, i) in styles(RES['app'], False).items() if re.match(r'Peanuts(Colors|Ground)\.', n)}
        self.assertGreater(len(looks), 5)
        for n, items in looks.items():
            self.assertTrue({'pnText', 'pnText2'} <= items.keys(), n)


if __name__ == '__main__':
    unittest.main()
