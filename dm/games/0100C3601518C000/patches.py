# Sid Meier's Civilization VII (0100C3601518C000): its main has hand-written blocks that save x1-x17 in a 0x98-byte stack frame around an svc GetInfo (four in 1.5.0.1:
# main+0x4e8a14, +0x556914, +0x57e914, +0x57ec18). The Switch runs them with sp 8 bytes off; Android's kernel raises SIGBUS at their first store. README.md, "Found on this game".
RULES = {'odd_sp_frames': "four hand-written blocks around svc GetInfo keep a 0x98-byte frame: SIGBUS (BUS_ADRALN, the address is sp) in the menus without it"}
BINDING = [
    {'what': 'Stack frames of an odd size rounded up to 16 bytes', 'now': 'game', 'goal': 'host', 'purpose': 'runtime',
     'why': 'the Switch runs code with sp 8 bytes off and Android raises SIGBUS at its first store; the rule finds the frames by their shape, not by an address',
     'blocked': 'the rule is on only where a profile names it, until it was run over the modules of the other games'},
]
