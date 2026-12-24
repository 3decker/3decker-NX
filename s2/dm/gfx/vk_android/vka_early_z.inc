// PRAGMATA (0400C76024710000, v196608): the 156 pixel shaders whose NVN2 control section has byte +0x5a set, sorted. 152 of them store to memory; all six dear tile materials of the first
// corridor are here and none of its geometry materials. Taken for NVN's +0x718 (early fragment tests, dmsh_build.py early_fragment_tests), which job_for does not read from an NVN2 section
static const uint64_t EARLY_Z_KEYS[] = {
    0x050ae49585a58833ull, 0x05c51f09803833a1ull, 0x06aecd00d269a403ull, 0x07814cb41d3adde0ull, 0x0875eb87383d3638ull, 0x09fbc9b6ca4ff746ull, 0x0a5ab8ecfc25b0e0ull, 0x0d0d3f99ef3cc0faull,
    0x1386f7fd58f7fdf1ull, 0x158edb39340cf226ull, 0x185baf4787406a8cull, 0x1902720f0b104ba0ull, 0x19b8eb542d4afc02ull, 0x1cba2facf8d1bb15ull, 0x1d5517ea818fc12full, 0x1d7763151eee84e9ull,
    0x232c982af65b8accull, 0x283d53a2afb04a24ull, 0x28d7e6b6cbd4a464ull, 0x29aaaa79c45d841bull, 0x2aab75b5ac59be0aull, 0x2c4eb99969ae99a7ull, 0x2d0e5418125d73f2ull, 0x2f839c16d4cad231ull,
    0x32208bd0e34b4803ull, 0x32a8d9035cd522a8ull, 0x33e3865b14de89b4ull, 0x3491890f78b9d332ull, 0x398e1c63c5d8873full, 0x3be9d744798ed81full, 0x3d0ffabd24fb5d47ull, 0x404186fe590ba5f9ull,
    0x437c26f3b71cef43ull, 0x44fb486a4cc95059ull, 0x461e492b1a0452fbull, 0x4677fd9a4caac3f3ull, 0x47f39e67ed1321ceull, 0x4936095844d04532ull, 0x4a9d4507eea6c837ull, 0x4b6659f888f2b0d1ull,
    0x4cd506d0f968320aull, 0x4f06f72863219856ull, 0x4f2cbcbf0d0668afull, 0x5206508261edf767ull, 0x52d69327756885d0ull, 0x54de8b04e65a8948ull, 0x585d0dd507dcf0dfull, 0x5892cb677a85e1c9ull,
    0x58c52ff101737b27ull, 0x59987e0019c28700ull, 0x5ec8f4f67cca87caull, 0x692de5c39bfcd33dull, 0x6ae039e6a887a6f3ull, 0x6d4deda26270ed1dull, 0x6e27daa103cfe78aull, 0x6eb26b792fae80f9ull,
    0x6fceeb91e259a3bbull, 0x725357242d928b0aull, 0x7477248fe8bb81d1ull, 0x75decfa310c519e8ull, 0x767fe68c5aaac6a4ull, 0x77352d61aa408bbfull, 0x7a8b7b40d13e6da2ull, 0x7cab9c69083d0ddaull,
    0x7d4414f9241c49b6ull, 0x7e75a34bdb853ef9ull, 0x7fea4c18187bd753ull, 0x8384390372ff7c64ull, 0x83923522831e6c25ull, 0x87bc9f4e4278bda7ull, 0x8960a212583e9c34ull, 0x899080a63cb12be1ull,
    0x89c3aa04f342edcfull, 0x8a47660835959933ull, 0x8a8d60665e128044ull, 0x8b7f5a8e9b37ff40ull, 0x8c607ef05ce64d59ull, 0x8e182922f004db85ull, 0x8ffd616eac1618c3ull, 0x9084720702a412deull,
    0x91b177ef835f1888ull, 0x93dc04123a88c58cull, 0x977a750917075863ull, 0x99db9f0f885ae9edull, 0x9c045635fda5ae99ull, 0x9c8e674ae3fe1279ull, 0x9e6b4ab56536b44eull, 0x9f62f5313cf652dfull,
    0x9f7b5cf6d48e39c8ull, 0x9f9e4532be482ad0ull, 0xa14aa730f473bb2cull, 0xa3386aae65634de5ull, 0xa37ad60934c8deeaull, 0xa59be0dd7bc01853ull, 0xa689530d00090ebfull, 0xa7792ff1245310eaull,
    0xa97066b9b7a8942aull, 0xaa9456dce904aa5aull, 0xaae08f0718f8946bull, 0xb29c150a91707589ull, 0xb3afa935f892340full, 0xb6aa0f0887434821ull, 0xb6d9c91d60ae7c37ull, 0xb7e72a2f2d7b3909ull,
    0xb9300f394cac8994ull, 0xbb72727ace440ce1ull, 0xbbcd500747949819ull, 0xbd96c99cfd1d7d47ull, 0xbe8eeaa7d7c2261full, 0xbf8e221142bf0f6aull, 0xc015f917ac7167d9ull, 0xc0b9d1a06afd602bull,
    0xc12d1a32fcf4061cull, 0xc1e78f70f8137817ull, 0xc687a1084687d59dull, 0xc6bd1adb634f94f2ull, 0xc89d96d9ee0e9c77ull, 0xc980e09ba92e56e3ull, 0xcd9647acd4aa6349ull, 0xce618db5d6795994ull,
    0xcf765532065167d3ull, 0xd24a41f243a7596dull, 0xd27ad6f05af2b473ull, 0xd3786b56d75cc48cull, 0xd48b1d6fd6bf2ca4ull, 0xd63e3445b664670bull, 0xd95459e2d486c6d3ull, 0xda702b61d4a30a96ull,
    0xde83bae288a660bdull, 0xe150c44c1348b168ull, 0xe1def369be27e3baull, 0xe3114ad941ab62d1ull, 0xe39ace2f24abc107ull, 0xe52c75c1a6b070eaull, 0xe589967980e099ffull, 0xe7751ae1dbad7896ull,
    0xe7dab364fcfdab56ull, 0xebdb7649b48e32bdull, 0xec09c702ad8df784ull, 0xecba0134217fa628ull, 0xecf0b0a94fc6bfe3ull, 0xeeaf2d6ca4871619ull, 0xf29bd54454174c6dull, 0xf3c3173f165a9bbbull,
    0xf3e494efdc8abf0aull, 0xf4bda716a9b5519cull, 0xf7d5cd3b438b33fbull, 0xf80ea992d022cff6ull, 0xf852c464d6f95183ull, 0xf94f37197cf4e1e2ull, 0xf9a45b8e934202afull, 0xfab946161eaae1d9ull,
    0xfb218972fce35a1dull, 0xfc02a6403b4b6cd8ull, 0xfc9f9021ac63641aull, 0xfde5fdc2150d6af9ull,
};
