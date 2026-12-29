# Sid Meier's Civilization VII (0100C3601518C000): its main has hand-written blocks that save x1-x17 in a 0x98-byte stack frame around an svc GetInfo (four in 1.5.0.1:
# main+0x4e8a14, +0x556914, +0x57e914, +0x57ec18). The Switch runs them with sp 8 bytes off; Android's kernel raises SIGBUS at their first store. README.md, "Found on this game".
RULES = {'odd_sp_frames': "four hand-written blocks around svc GetInfo keep a 0x98-byte frame: SIGBUS (BUS_ADRALN, the address is sp) in the menus without it"}
