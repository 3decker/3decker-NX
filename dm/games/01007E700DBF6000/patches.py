# MY HERO ONE'S JUSTICE 2 (01007E700DBF6000), update 1.1.5: the one jump table of its main the rewriter had no form for, from igawa6/peanuts-native #1028 (codetz7; GPL-3.0-or-later).
# dm/tools/patch_nso.py registered_jump_table checks it against the table's own bytes and asks for it only when nothing else reads the table
JUMP_TABLES = {
    '29e1cd0fbb24697e379da855ca5c367b': {
        0x1c58cac: (0x58228a8, [0x1c58cb0, 0x1c58cbc, 0x1c58cc8, 0x1c58cd4, 0x1c58ce0]),
    },
}

BINDING = [{'what': "the targets of main's jump table at +0x1c58cac", 'now': 'build', 'goal': 'unreviewed', 'purpose': 'runtime',
            'why': 'the rewriter had no form for this jump table; its author read it by hand', 'checked': "its author's run on a POCO Pad X1; not run in this app"}]
