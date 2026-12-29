# Sid Meier's Civilization VII (0100C3601518C000): its main has hand-written blocks that save x1-x17 in a 0x98-byte stack frame around an svc GetInfo (four in 1.5.0.1:
# main+0x4e8a14, +0x556914, +0x57e914, +0x57ec18). The Switch runs them with sp 8 bytes off; Android's kernel raises SIGBUS at their first store. README.md, "Found on this game".
RULES = {'odd_sp_frames': "four hand-written blocks around svc GetInfo keep a 0x98-byte frame: SIGBUS (BUS_ADRALN, the address is sp) in the menus without it"}
BINDING = [
    {'what': 'stack frames of an odd size around svc GetInfo rounded up to 16 bytes', 'now': 'game', 'goal': 'host', 'purpose': 'runtime',
     'why': "the Switch lets sp be 8 bytes off and Android's kernel does not; as every game's rule it would change their module keys, so it is named by the one game known to need it",
     'checked': 'not yet on a phone; test_sp_frame'},
]
