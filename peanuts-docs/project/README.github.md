<h1 align="center">Peanuts Native</h1>

<p align="center">
  Nintendo Switch games running natively on Android dual-screen handhelds, with a live companion on the second screen.
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/release-0.2.2.1-brightgreen">
  <img alt="license" src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue">
  <img alt="platform" src="https://img.shields.io/badge/platform-Android%2013%2B-green">
</p>

> [!NOTE]
> Peanuts Native is in development. The current release is on the [releases page](https://github.com/igawa6/peanuts-native/releases). It is not affiliated with Nintendo.

## Contents <!-- PEANUTS -->

[Supported games](#supported-games) | [Features](#features) | [What you need](#what-you-need) | [Getting started](#getting-started) | [Settings](#settings-worth-knowing) | [Companions](#companions) | [FAQ](#faq) | [Contributing](#contributing) | [Credits](#credits-and-license) <!-- PEANUTS -->

## What it is

Peanuts Native turns a dump of a Switch 1 game you own into an Android app on your phone. It is not an emulator. The
game's own ARM64 code is rewritten to run directly on the phone's CPU, its graphics are replayed on Vulkan, and its
shaders are translated on the device. Everything happens on the phone: you pick the game file, tap Build, and play.

On a dual-screen handheld such as the AYN Thor, the game plays on the top screen and the bottom screen shows a
companion for that game: a map, your party, items or quests, read live from the running game and touchable. Companions
use the same package format as [Eden Duo](https://github.com/igawa6/eden-duo), so Eden Duo companions install here
too. Each needs the game versions it was made for.

## Supported games

<!-- PEANUTS begin: the Supported games table, written by peanuts/scripts/games_catalog.py from peanuts/games.tsv, peanuts/release-titles.txt and the profiles. Edit peanuts/games.tsv, not this table -->

This table has the 1195 Switch 1 games with a profile in Peanuts Native 0.2.2.1. A profile is how the app prepares a game, not a promise that it works: many of these games are untested. The [compatibility list](https://github.com/3decker/3decker-NX/blob/compatibility/COMPATIBILITY.md) has what players report of each game. The table also lists 1 Switch 2 game that the same engine plays, not counted here: Yoshi and the Mysterious Book. The count of Switch 1 profiles is 22 higher than that number, because 22 of them are for another program of a game listed here. The Companion column shows whether a game appears in the Eden Duo Companions catalog, and Brought by the community members who brought a game to Peanuts Native. Updates are shown as version numbers or numeric update IDs.

| Game | Title ID | Game update | Companion | Brought by |
|---|---|---|---|---|
| #DRIVE Rally | `010083802449A000` | 1.0.1 | No |  |
| 13 Sentinels: Aegis Rim | `01003FC01670C000` | 1.10 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| 13 Sentinels: Aegis Rim (Asia) | `01008D7016438000` | 1.00 | No |  |
| 13 Sentinels: Aegis Rim (Japan) | `010045C014650000` | 1.00 | No |  |
| 80's OVERDRIVE | `01006B1011B9E000` | 1.1.0 | No |  |
| A Little to the Left | `0100354017668000` | 3.6.0 | No |  |
| A Short Hike | `01004890117B2000` | 1.9.21.1 | No |  |
| A-Train: All Aboard! Tourism | `0100A3E010E56000` | 1.0.1 | No |  |
| A.O.T. 2: Final Battle | `0100F6C00641C000` | v917504 | No |  |
| Absolum | `0100A83022A22000` | 1.1.1, 1.1.2, 1.23 | No |  |
| ABZU | `0100C1300BBC6000` | v0 | No |  |
| ACA NEOGEO METAL SLUG | `0100EBE002B3E000` | 1.0.2 | No |  |
| ACA NEOGEO METAL SLUG 2 | `010086300486E000` | 1.0.0 | No |  |
| ACA NEOGEO METAL SLUG 3 | `0100BA8001DC6000` | 1.0.2 | No |  |
| ACA NEOGEO METAL SLUG 4 | `01009CE00AFAE000` | 1.0.1 | No |  |
| ACA NEOGEO METAL SLUG 5 | `01004C000AFDC000` | 1.0.0 | No |  |
| ACA NEOGEO METAL SLUG X | `01008FD004DB6000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS '94 | `0100EB2001DCC000` | 1.0.1 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS '95 | `01009DC001DB6000` | 1.0.1 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS '96 | `01006F0004FB4000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS '97 | `0100170008728000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS '98 | `0100B42001DB4000` | 1.0.2 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS '99 | `0100583001DCA000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS 2000 | `0100B97002B44000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS 2001 | `010048200AFC2000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS 2002 | `0100CFD00AFDE000` | 1.0.0 | No |  |
| ACA NEOGEO THE KING OF FIGHTERS 2003 | `0100EF100AFE6000` | 1.0.0 | No |  |
| Ace Attorney Investigations Collection | `010005501E68C000` | 1.0.0.2 | No |  |
| ACE COMBAT™7: SKIES UNKNOWN DELUXE EDITION | `0100E3401D660000` | 1.0.0 | No |  |
| ACE COMBAT™7: SKIES UNKNOWN DELUXE EDITION | `010039301B7E0000` | 1.0.0 | No |  |
| Advance Wars 1+2: Re-Boot Camp | `0100300012F2A000` | 1.0.0 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Aeterna Noctis | `0100EB60159E4000` | 3.2.000 | No |  |
| AI: THE SOMNIUM FILES | `010089B00D09C000` | 1.0.1 | No |  |
| AI: THE SOMNIUM FILES - nirvanA Initiative | `0100713016CCC000` | 1.0.2 | No |  |
| Akai Katana Shin | `0100BE6017C7A000` | 1.0.1 | No |  |
| Alan Wake Remastered | `0100623017A58000` | 1.0.1 | No |  |
| Alba | `01007FB013B10000` | 1.2.3, 1.0.1 | No |  |
| Alba (Japanese release) | `0100A7A01538C000` | 1.0.1 | No |  |
| Alien: Isolation | `010075D00E8BA000` | 1.1 | No |  |
| Angel at Dusk | `010036C01F8D8000` | 2.08 | No |  |
| Animal Crossing: New Horizons | `01006F8002326000` | 3.0.3 | Yes |  |
| Anomaly Agent | `010004401BFDE000` | 1.1.0.04 | No |  |
| ANONYMOUS;CODE | `0100A9B0187CA000` | 1.2.0 | No |  |
| Another Code: Recollection | `0100CB9018F5A000` | 1.0.0 | No |  |
| Another Crab's Treasure | `0100A21017C42000` | 2.0.001.6 | No |  |
| Another Eden Begins | `0100F3E024DFC000` | 1.0.0 | No |  |
| AO Tennis 2 | `010047000E9AA000` | 1.7.0 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Aokana - Four Rhythms Across the Blue | `0100990011866000` | 1.01 | No |  |
| APE OUT | `01005B100C268000` | 1.0.4 | No |  |
| Apollo Justice: Ace Attorney Trilogy | `010020D01B890000` | 1.0.1 | No |  |
| Arcade Archives TETRIS THE ABSOLUTE THE GRAND MASTER 2 PLUS | `0100EE601A408000` | 1.0.1 | No |  |
| ARK: Survival Evolved - Ultimate Survivor Edition | `0100D4A00B284000` | 2.0.15 | No |  |
| ARMS | `01009B500007C000` | 5.5.1 | No |  |
| Art of Balance | `01008EC006BE2000` | 1.1 | No |  |
| art of rally | `0100A88012504000` | 1.1.9 | No |  |
| Assassin's Creed® Ⅲ Remastered | `01007F600B134000` | 1.0.0, 1.0.3 | No |  |
| Assassin's Creed: The Rebel Collection - Assassin's Creed IV: Black Flag | `010044700DEB0000` | 1.0.0 | No |  |
| Assassin’s Creed® The Ezio Collection | `0100670014482000` | 1.3 | No |  |
| Assault Android Cactus+ | `0100DF200B24C000` | 1.0.2 | No |  |
| ASTLIBRA Revision | `0100F8D01A06E000` | 1.1.0 | No | <a href="https://github.com/ydorb-design"><img src="https://img.shields.io/badge/ydorb--design-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ydorb-design"></a> |
| ASTLIBRA Revision GAIDEN | `010052A01E9C0000` | 1.0.6 | No |  |
| Astral Chain | `01007300020FA000` | 1.0.1 | No |  |
| ASTRONEER | `0100E63013E60000` | 1.45.1.0 | No |  |
| Atari 50: The Anniversary Celebration | `010099801870E000` | 1.0.11 | No |  |
| Atelier Ayesha: The Alchemist of Dusk DX | `0100D9D00EE8C000` | 1.0.0 | No |  |
| Atelier Escha & Logy: Alchemists of the Dusk Sky DX | `0100E5600EE8E000` | 1.0.0 | No |  |
| Atelier Firis: The Alchemist and the Mysterious Journey DX | `010023201421E000` | 1.0.4 | No |  |
| Atelier Lydie & Suelle: The Alchemists and the Mysterious Paintings DX | `01001A5014220000` | 1.0.3 | No |  |
| Atelier Resleriana: The Red Alchemist & the White Guardian | `01000F9020CD4000` | 1.4b | No |  |
| Atelier Ryza 2: Lost Legends & the Secret Fairy | `01009A9012022000` | 1.0.7 | No |  |
| Atelier Ryza 2: Lost Legends & the Secret Fairy DX | `01004D5023B32000` | 1.1.0 | No |  |
| Atelier Ryza 2: Lost Legends & the Secret Fairy DX (Asia) | `01005E9023A14000` | 1.1.0 | No |  |
| Atelier Ryza 3: Alchemist of the End & the Secret Key | `010095E018944000` | 1.6.0 | No |  |
| Atelier Ryza 3: Alchemist of the End & the Secret Key DX | `0100A4C023B34000` | 1.1.0 | No |  |
| Atelier Ryza: Ever Darkness & the Secret Hideout DX | `0100199023B2E000` | 1.2.0 | No |  |
| Atelier Ryza: Ever Darkness & the Secret Hideout DX (Asia) | `01003B7023A12000` | 1.2.0 | No |  |
| Atelier Sophie: The Alchemist of the Mysterious Book DX | `0100D8701421C000` | 1.0.3 | No |  |
| Atelier Yumia: The Alchemist of Memories & the Envisioned Land | `0100544020572000` | 1.7.0 | No |  |
| Atelier Yumia: The Alchemist of Memories & the Envisioned Land (Japanese version) | `010054A020574000` | 1.0.1 | No |  |
| Attack on Titan 2 | `010034500641A000` | 1.0.14 | No |  |
| Avatar Legends™: The Fighting Game | `0100CBB027BA4000` | 1.0.5 | No |  |
| Axiom Verge | `0100052004384000` | 1.0.3, 1.0.5 | No |  |
| Baba Is You | `01002CD00A51C000` | 1.0.12 | No |  |
| Bad North | `0100E98006F22000` | 2.00 | No |  |
| BAKERU | `01007CD01FAE0000` | 1.0.2.1 | No |  |
| Balatro | `0100CD801CE5E000` | 1.1.3 | No |  |
| BALL x PIT | `010086A022444000` | 1.293, 1.308 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Bastion | `010038600B27E000` | 1.0.0 | No |  |
| Baten Kaitos I & II HD Remaster | `0100C07018CA6000` | 1.0.3 | No |  |
| Batman - The Telltale Series | `0100011005D92000` | 1.0.4 | No |  |
| Batman: Arkham Asylum | `0100E870163CA000` | 1.0.0, 1.0.1 | No | <a href="https://github.com/murizada1"><img src="https://img.shields.io/badge/murizada1-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="murizada1"></a> |
| Batman: Arkham City | `01003F00163CE000` | 1.0.1, 1.0.2 | No |  |
| Batman: Arkham Knight | `0100ACD0163D0000` | 1.0.5 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Batman: The Enemy Within | `0100E6300AA3A000` | 1.0.3 | No |  |
| Battle Brothers | `0100C5000F294000` | 1.14.0 | No | <a href="https://github.com/marojiro"><img src="https://img.shields.io/badge/marojiro-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="marojiro"></a> |
| Bayonetta | `010076F0049A2000` | 1.1 | No |  |
| Bayonetta 2 | `01007960049A0000` | 1.2 | No |  |
| Bayonetta 3 | `01004A4010FEA000` | 1.2.0 | No |  |
| Bayonetta Origins: Cereza and the Lost Demon | `0100CF5010FEC000` | 1.0.0 | No |  |
| Ben 10 | `01006E1004404000` | 1.0.0 | No |  |
| Ben 10: Power Trip | `01009CD00E3AA000` | v0 | No |  |
| BEYBLADE X EVOBATTLE | `0100D9702286C000` | 1.1.6 | No |  |
| Beyond Blue | `0100DBC012C9E000` | v0 | No |  |
| Big Brain Academy: Brain vs. Brain | `0100620012D6E000` | 1.2.0 | No |  |
| Big Buck Hunter: Ultimate Trophy | `0100DC802164A000` | 0.1.2 | No |  |
| Biomutant | `01004BA017CD6000` | 1.0.2 | No |  |
| BioShock 2 Remastered | `01002620102C6000` | 1.0.2 | No |  |
| BioShock Infinite: The Complete Edition | `0100D560102C8000` | 1.0.1 | No |  |
| BioShock Remastered | `0100AD10102B2000` | 1.0.2, 1.0.3 | No |  |
| Biped | `010067E01198A000` | 2.0.0 | No |  |
| Biped | `010053B0117F8000` | 1.1.0 | No |  |
| Biped (Chinese release) | `0100ABA011FC0000` | 1.1.0 | No |  |
| Biped 2 | `01004240237F6000` | 2.0.1 | No |  |
| Blanc | `010039501405E000` | 1.1.2 | No |  |
| Blasphemous | `0100698009C6E000` | 1.0.8 | No |  |
| Blasphemous 2 | `010040801A4C8000` | 1.0.8 | No |  |
| BLAZBLUE CENTRALFICTION Special Edition | `0100EE800C93E000` | 1.0.1 | No |  |
| BlazBlue Entropy Effect X | `01003DA0254A4000` | ~ion20250925.26 | No |  |
| BlazBlue: Cross Tag Battle | `010090F00A76A000` | 2.0.2 | No |  |
| Bloodstained: Curse of the Moon | `01004B800AF5A000` | 1.1.1 | No |  |
| Bloodstained: Curse of the Moon 2 | `01004680124E6000` | 1.3.2 | No |  |
| Bloodstained: Ritual of the Night | `0100BF500207C000` | 1.60 | No |  |
| BLUE REFLECTION Quartet: BLUE REFLECTION | `0100DBD024EF6005` | 1.0.0 | No |  |
| BLUE REFLECTION Quartet: Second Light | `0100DBD024EF6002` | 1.0.0 | No |  |
| Bluey's Quest For The Gold Pen | `0100EF802631A000` | 1.0.4 | No |  |
| Bluey: The Videogame | `01008C2019598000` | 1.0.13 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Bomb Rush Cyberfunk | `0100317014B7C000` | 1.0.20515 | No |  |
| Bookbound Brigade | `010054500F564000` | 1.0.2 | No |  |
| Boomerang Fu | `010081A00EE62000` | 1.4.0 | No |  |
| Borderlands 2 | `010096F00FF22000` | 1.0.0 | No |  |
| Borderlands 3 Ultimate Edition | `01009970122E4000` | 1.0.3 | No |  |
| Borderlands: Game of the Year Edition | `010064800F66A000` | 1.0.2 | No |  |
| BOXBOY! + BOXGIRL! | `010018300D006000` | 1.0.1 | No |  |
| Brain Memory Training Academy | `0100F5D01DA3A000` | 1.0.0 | No |  |
| BRAVELY DEFAULT Ⅱ | `01006DC010326000` | 1.0.0 | No |  |
| Bridge Constructor Portal | `010016E004796000` | 1.1 | No |  |
| Broforce | `010060A00B53C000` | 1.1.3167 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Brotato | `01002EF01A316000` | 1.1.14.5a, 1.1.15.4 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Brothers: A Tale of Two Sons | `01000D500D08A000` | 1.0.02 | No |  |
| Bulletstorm: Duke of Switch Edition | `01003DD00D658000` | 1.0.0 | No |  |
| BUNNY GARDEN 2 | `01007390285AE000` | 1.0.4 | No |  |
| Burnout Paradise Remastered | `0100DBF01000A000` | 1.0.0 | No | <a href="https://github.com/murizada1"><img src="https://img.shields.io/badge/murizada1-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="murizada1"></a> |
| BUSTAFELLOWS | `0100A9101418C000` | 1.0.3 | No |  |
| BUSTAFELLOWS season2 | `0100F6F0207CC000` | 1.0.3 | No |  |
| BZZZT | `010091201A3F2000` | 1.326 | No |  |
| Cadence of Hyrule: Crypt of the NecroDancer featuring The Legend of Zelda | `01000B900D8B0000` | 1.5.0 | No |  |
| Capcom Arcade 2nd Stadium | `0100DC60167B4000` | 1.0.5 | No |  |
| Capcom Arcade Stadium | `01001E0013208000` | 1.0.9 | No |  |
| CAPCOM BEAT 'EM UP BUNDLE | `010094E00B52E000` | 1.0.1 | No |  |
| CAPCOM FIGHTING COLLECTION | `01002DD016E50000` | 1.0.5 | No |  |
| Captain Toad: Treasure Tracker | `01009BF0072D4000` | 1.3.0, 1.4.2 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Captain Tsubasa 2: World Fighters | `01009720213B0000` | 1.0.6 | No |  |
| Captain Tsubasa: Rise of New Champions | `0100EAE010560000` | 1048576 | No |  |
| Cardfight!! Vanguard Dear Days 2 | `0100B6F01DAF6000` | 1.7.2 | No |  |
| CARRION | `0100B1600E9AE000` | 1.0.12 | No |  |
| Cars 3: Driven to Win | `01008D1001512000` | 1.0.0, 1.0.2 | No |  |
| Cars 3: Driven to Win (another edition) | `0100744001588000` | 1.0.0, 1.0.2 | No |  |
| Castlevania Dominus Collection | `0100FA501AF90000` | 1.3.1 | No |  |
| Castlevania: Belmont's Curse | `0100BA4026E94000` | 1.1.0, 1.1.4 | Yes |  |
| Cat Quest III | `010088501B8F2000` | 1.4.7 | No |  |
| Catherine: Full Body | `0100BF00112C0000` | 1.0.1a | No |  |
| Cave Story+ | `0100B7D0022EE000` | 1.3 | No |  |
| Celeste | `01002B30028F6000` | 1.3.0.0, 1.4.1.1 | No |  |
| Chained Echoes | `0100C510166F0000` | 1.41 | Yes |  |
| Chants Of Sennaar | `0100543019CB0000` | 1.0.3 | No |  |
| Chicory: A Colorful Tale | `0100DEC01622A000` | 1.0.4 | No |  |
| Child of Light Ultimate Edition (standalone) | `01007D000AD8A000` | 1.0 | No |  |
| Child of Light Ultimate Edition + Valiant Hearts: The Great War | `01006C70146A2000` | 1.0 | No |  |
| CHRONO CROSS: THE RADICAL DREAMERS EDITION | `0100AC20128AC000` | 1.0.3 | No |  |
| Circuit Superstars | `010001000EB0C000` | 1.6.0 | No |  |
| Cities: Skylines - Nintendo Switch Edition | `0100D8800B87C000` | 1.0.3.37670 | No |  |
| Citizen Sleeper | `0100A650179CA000` | 1.4.9 | No |  |
| Citizen Sleeper 2: Starward Vector | `0100B4001F81C000` | 1.1.14, 1.2.26 | No |  |
| CloverPit | `0100ABA02501A000` | 1.4.2 | No |  |
| CONERU -DIMENSION GIRL- | `010008A021BF4000` | 1.6.0 | No |  |
| Constance | `010030B01DC52000` | 1.1.2.18259 | No |  |
| Contra Anniversary Collection | `0100DCA00DA7E000` | 1.1.1 | No |  |
| Contra: Operation Galuga | `0100CF401A98E000` | 1.0.2 | No |  |
| Core Keeper | `010070201D1BA000` | 1.3.0.5 | No |  |
| Cosmo Dreamer | `01008A301952C000` | 1.0.1 | No |  |
| COTTON Fantasy | `0100F67016E1E000` | 1.00 | No |  |
| Cotton Reboot High Tension! | `010050001F7E4000` | 1.0.6 | No |  |
| Cotton Reboot! | `01005E8013CD8000` | 1.0.2 | No |  |
| Cozy Land | `0100777022394000` | 1.0.0 | No |  |
| Crash Bandicoot 4: It's About Time | `010073401175E000` | 1.2 | No | <a href="https://github.com/aaron4567891-prog"><img src="https://img.shields.io/badge/aaron4567891--prog-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="aaron4567891-prog"></a> |
| Crash Bandicoot N. Sane Trilogy | `0100D1B006744000` | 1.0.0 | No | <a href="https://github.com/Sed-El"><img src="https://img.shields.io/badge/Sed--El-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Sed-El"></a> |
| Crash Team Racing Nitro-Fueled | `0100F9F00C696000` | 1.0.15 | Yes |  |
| Cricket 24 | `010026501B4C6000` | 1.2.0 | No |  |
| CRISIS CORE –FINAL FANTASY VII– REUNION | `01004BC0166CC000` | 1.0.0, 1.0.4 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| CrossCode | `01003D90058FC000` | 1.0.19 | No |  |
| Cruis'n Blast | `0100B41013C82000` | 1.07 | No |  |
| CRYMACHINA | `01001AD01ABE8000` | 1.2.0 | No |  |
| CRYMACHINA (NIS America release) | `010055B01AA08000` | v196608 | No |  |
| Crypt of the NecroDancer | `0100CEA007D08000` | 4.2.1-b5668 | No |  |
| Crypt of the NecroDancer (Japanese release) | `01000E10094D0000` | v393216 | No |  |
| Crysis 2 Remastered | `0100582010AE0000` | 1.3.0 | No |  |
| Crysis 3 Remastered | `0100CD3010AE2000` | 1.3.0 | No |  |
| Crysis Remastered | `0100E66010ADE000` | 1.8.0 | No |  |
| CRYSTAR | `0100E7B016778000` | 1.0.2 | No |  |
| Cubic Cosmos | `01000500296CA000` | 1.3 | No |  |
| Cult of the Lamb | `01002E7016C46000` | 1.5.28 | Yes | <a href="https://github.com/bryan-era24"><img src="https://img.shields.io/badge/bryan--era24-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="bryan-era24"></a> |
| Cultist Simulator: Initiate Edition | `01006F40119B6000` | 1.0 | No |  |
| Cuphead | `0100A5C00D162000` | 1.3.7 | No |  |
| Curious Expedition | `010079500E0DA000` | 1.0.4 | No |  |
| Curious Expedition 2 | `010033500E0DC000` | 3.3.2 | No |  |
| Cytus α | `010063100B2C2000` | 1.0.6 | No |  |
| DAEMON X MACHINA | `0100B6400CA56000` | 1.4.2 | No |  |
| DAEMON X MACHINA (Japanese and Asian release) | `0100CB8005B26000` | 1.4.2 | No |  |
| Danganronpa 2: Goodbye Despair Anniversary Edition | `010083A014174000` | 1.0.1 | No |  |
| Danganronpa 2: Goodbye Despair Anniversary Edition (Asian release) | `01000D20140F0000` | 1.0.1 | No |  |
| Danganronpa S: Ultimate Summer Camp | `0100DF3014170000` | 1.0.3 | No |  |
| Danganronpa S: Ultimate Summer Camp (Asian release) | `0100AA50140CA000` | 1.0.3 | No |  |
| Danganronpa V3: Killing Harmony Anniversary Edition | `010083A016192000` | 1.0.2 | No |  |
| Danganronpa V3: Killing Harmony Anniversary Edition | `010063F014176000` | 1.0.2 | No |  |
| Danganronpa V3: Killing Harmony Anniversary Edition (Asian release) | `01001AB0140F2000` | 1.0.2 | No |  |
| Danganronpa V3: Killing Harmony Anniversary Edition (Chinese release) | `01000F5014620000` | 1.0.2 | No |  |
| Danganronpa: Trigger Happy Havoc Anniversary Edition | `0100812014172000` | 1.0.1 | No |  |
| Danganronpa: Trigger Happy Havoc Anniversary Edition (Asian release) | `0100BF70140EE000` | 1.0.1 | No |  |
| Dark Auction | `010029A0250DE000` | 1.0.7 | No |  |
| DARK SOULS: REMASTERED | `01004AB00A260000` | 1.0.3 | No |  |
| Darkest Dungeon | `01008F1008DA6000` | 1.3.0 | No |  |
| Darkest Dungeon II | `0100E5E01C098000` | 1.0.9, 1.1.0 | No |  |
| Darksiders II Deathinitive Edition | `010071800BA98000` | 1.0.0 | No |  |
| Darksiders III | `0100F8F014190000` | 1.0.1 | No |  |
| Darksiders Warmastered Edition | `0100E1400BA96000` | 1.0.0 | No |  |
| Darkwood | `010033500B7B6000` | 1.0.5 | No |  |
| DAVE THE DIVER | `010097F018538000` | 1.0.6.1267 | Yes |  |
| Dead Cells | `0100646009FBE000` | 1.25.0 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| DEAD OR ALIVE Xtreme 3 Scarlet | `01009CC00C97C000` | 1.0.6 | No | <a href="https://github.com/marojiro"><img src="https://img.shields.io/badge/marojiro-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="marojiro"></a> |
| Death end re;Quest Code Z | `0100B4D023D4C000` | 1.0.0 | No |  |
| Death's Door | `0100B31015AF8000` | 1.1.6a | No |  |
| Deathsmiles I・II | `01009120119B4000` | 1.0.5 | No |  |
| Deep Rock Galactic: Survivor | `01003EC027CC8000` | 1.0.3 | No |  |
| Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles | `0100309016E7A000` | 1.53 | No |  |
| Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles (Japanese release) | `0100285016010000` | 1.53 | No |  |
| Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles (Korean release) | `01004B2016E7C000` | 1.53 | No |  |
| Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles 2 | `0100AD80208A8000` | 1.80, 2.01 | No |  |
| Demon Slayer -Kimetsu no Yaiba- The Hinokami Chronicles 2 (Korean release) | `01001080208AA000` | 1.80 | No |  |
| DEMONS' NIGHT FEVER | `0100B8E026374000` | 1.0.0 | No |  |
| Depixtion | `0100C9100FAE2000` | 1.5 | No |  |
| Depixtion (another edition) | `0100FF1011870000` | 1.5 | No |  |
| Destroy All Humans! | `01009E701356A000` | 1.0.0, 1.0.1 | No |  |
| Devil May Cry 3 Special Edition | `01007B600D5BC000` | 1.0.0, 1.0.1 | No |  |
| Diablo II: Resurrected | `0100726014352000` | 1.0.34.0 | No |  |
| Diablo III: Eternal Collection | `01001B300B9BE000` | 2.7.7.92380 | Yes |  |
| Diablo III: Eternal Collection (Japanese release) | `010032F00C04A000` | v1310720 | No |  |
| Dicevaders | `01000C0029156000` | 1.0.1 | No |  |
| Digimon Story Cyber Sleuth: Complete Edition | `010014E00DB56000` | 1.0.3 | No |  |
| Digimon Story Time Stranger | `010062E01FE0C000` | 1.2.2 | Yes | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Disco Elysium - The Final Cut | `01006C5015E84000` | v851968 | No |  |
| Disgaea 4 Complete+ | `0100A9800E9B4000` | 1.1.0 | No |  |
| Disgaea 4 Complete+ (KR) | `0100D8400F816000` | 1.1.0 | No |  |
| Disgaea 7: Vows of the Virtueless | `01008D501A326000` | 1.3.1 | No |  |
| Disney Dreamlight Valley | `0100D39012C1A000` | 1.25.3 | Yes |  |
| Disney Epic Mickey: Rebrushed | `0100DA201EBF8000` | 1.0.4 | No |  |
| Disney Illusion Island | `0100FA401961E000` | 1.3.1 | No |  |
| Dispatch | `01008BA02525A000` | 1.0.19657 | No | <a href="https://github.com/delusional-png"><img src="https://img.shields.io/badge/delusional--png-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="delusional-png"></a> |
| Divinity: Original Sin 2 - Definitive Edition | `010027400CDC6000` | 1.0.12 | No |  |
| Dog Man: Mission Impawsible | `0100D90020486000` | v327680 | No |  |
| Dome Keeper | `0100316025376000` | 1.0.1 | No |  |
| Don't Starve | `0100751007ADA000` | 1.0.10 | No |  |
| Donkey Kong Country Returns HD | `01009D901BC56000` | 1.1.0 | No | <a href="https://github.com/aaron4567891-prog"><img src="https://img.shields.io/badge/aaron4567891--prog-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="aaron4567891-prog"></a> |
| Donkey Kong Country: Tropical Freeze | `0100C1F0051B6000` | 1.0.2 | Yes | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| DOOM 3 | `010029D00E740000` | 1.0.5 | No |  |
| DOOM Eternal | `0100B1A00D8CE000` | 1.14, 1.15 | No |  |
| Doraemon Story of Seasons | `010073700E412000` | 1.1.0 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Doraemon Story of Seasons - Friends of the Great Kingdom | `01008EE0177A8000` | 1.1.2, 1.3.0 | No |  |
| Doraemon Story of Seasons: Friends of the Great Kingdom | `01009B50139A8000` | 1.3.0 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Double Dragon & Kunio-kun: Retro Brawler Bundle | `0100C0E00F0AC000` | 1.0.0 | No |  |
| Double Dragon Gaiden: Rise of the Dragons | `01005D001AE48000` | 1.0.15 | No |  |
| Double Dragon Gaiden: Rise of the Dragons (Asian release) | `010010401BC1A000` | v458752 | No |  |
| Double Dragon Revive | `01006AE02236C000` | 1.0.0, N1.10 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Downwell | `010093D00C726000` | 1.0.2 | No |  |
| Dr Kawashima's Brain Training for Nintendo Switch (Korea) | `010062200D392000` | 1.0.0 | No |  |
| Dr Kawashima’s Brain Training for Nintendo Switch | `0100ED000D390000` | 1.2.0 | No |  |
| DRAGON BALL FIGHTERZ | `0100A250097F0000` | 1.0.0, 1.33 | No | <a href="https://github.com/dnyan007"><img src="https://img.shields.io/badge/dnyan007-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="dnyan007"></a> |
| DRAGON BALL XENOVERSE 2 FOR NINTENDO SWITCH | `010078D000F88000` | 1.26.01, 1.27.00 | No |  |
| DRAGON BALL Z: KAKAROT + A NEW POWER AWAKENS SET | `010051C0134F8000` | 1.70 | No |  |
| DRAGON BALL: Sparking! ZERO | `010035F022078000` | 1.0.0, 2.0.76 | Yes | <a href="https://github.com/dnyan007"><img src="https://img.shields.io/badge/dnyan007-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="dnyan007"></a> |
| Dragon Loop | `010076202629E000` | 1.0.2 | No |  |
| DRAGON QUEST BUILDERS 2 | `010042000A986000` | 1.7.3d | Yes |  |
| Dragon Quest Builders 2 | `01001C500E72E000` | 1.7.3 | No |  |
| DRAGON QUEST I & II HD-2D Remake | `0100D7C01F254000` | 1.0.2 | No | <a href="https://github.com/KylerN45"><img src="https://img.shields.io/badge/KylerN45-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="KylerN45"></a><br><a href="https://github.com/giftederic"><img src="https://img.shields.io/badge/giftederic-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="giftederic"></a> |
| DRAGON QUEST III HD-2D Remake | `01003E601E324000` | 1.1.2 | Yes |  |
| Dragon Quest Monsters: The Dark Prince | `0100A77018EA0000` | 1.0.0, 1.0.6 | No |  |
| DRAGON QUEST MONSTERS: The Withered World | `01000F1021FB0000` | 1.0.1 | No |  |
| DRAGON QUEST VII Reimagined | `0100A9D01C446000` | 1.0.0, 1.1.0, 1.2.0 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| DRAGON QUEST VII Reimagined (Asian version) | `0100505021440000` | 1.1.0, 1.2.0 | No |  |
| DRAGON QUEST X Rise of the Five Tribes Offline | `0100E2E0152E4000` | 2.0.1 | No |  |
| DRAGON QUEST XI S | `01006C300E9F0000` | 1.0.4 | Yes |  |
| Dragon's Dogma: Dark Arisen | `010032C00AC58000` | 1.0.0, 1.0.1 | No |  |
| Dreadout | `01000B202041A000` | 1.0.3 | No |  |
| DreadOut 2 | `010032B01C6F2000` | 0.7 | No | <a href="https://github.com/ridhanwara"><img src="https://img.shields.io/badge/ridhanwara-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ridhanwara"></a> |
| DREDGE | `01008CD0172D6000` | 1.5.3 | No |  |
| Dungeon Village 2 | `0100EA001813A000` | 1.32, 1.59 | No |  |
| Dungeons 4 - Nintendo Switch™ Edition | `0100F7901971C000` | v1.11 | No |  |
| Dungeons of Dreadrock - The Dead King's Secret | `0100DC601B96E000` | 1.07 | No |  |
| DUSK | `01007740160D4000` | 1.02 | No |  |
| Dying Light Platinum Edition | `01008C8012920000` | 1.0.5 | No |  |
| DYNASTY WARRIORS 8: Xtreme Legends Definitive Edition | `0100E9A00CB30000` | 1.0.0 | No |  |
| EA SPORTS FC 24 | `0100BDB01A0E6000` | 1.53.dd6d | No |  |
| EA SPORTS FC 25 | `010054E01D878000` | 1.7e.e73a | No |  |
| EA SPORTS FC 26 | `01004FF021942000` | 1.8b.4f9e | No |  |
| EA Sports FC 27 | `0100C49025D3E000` | 1.8c.cab1, 1.8d.6523, 1.8d.f570, 1.8f.2caf | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Eastward | `010071B00F63A000` | 1.0.0 | No |  |
| Eiyuden Chronicle: Hundred Heroes | `0100ED9018F3E000` | 1.0.7 | No |  |
| Eiyuden Chronicle: Rising | `010039B015CB6000` | 1.02 | No |  |
| Emio – The Smiling Man: Famicom Detective Club | `0100A9501759E000` | 1.0.0 | No |  |
| ENDER LILIES: Quietus of the Knights | `0100CCF012E9A000` | 1.1.5c | No |  |
| ENDER MAGNOLIA: Bloom in the Mist | `0100EF901E552000` | 1.1.1 | No |  |
| Endless Ocean Luminous | `010067B017588000` | 1.0.0 | No |  |
| Enter the Gungeon | `01009D60076F6000` | 2.1.92, 2.1.93 | No |  |
| ESCHATOS | `0100D11013E6A000` | 1.0.0 | No |  |
| ESP Ra.De. Ψ | `0100F9600E746000` | 1.4.1 | No |  |
| Eternal Palace Sakura | `0100BC402704C000` | 1.0.1 | No |  |
| Europa | `0100C8E01DD16000` | 1.4.0 | No |  |
| Everybody 1-2-Switch! | `01006F900BF8E000` | 1.0.1 | No |  |
| Exit the Gungeon | `0100DD30110CC000` | 2.1.3 | No |  |
| Factorio | `01004200189F4000` | 2.0.76, 2.0.77 | No |  |
| FANTASIAN Neo Dimension | `01001BB01E8E2000` | 1.0.0, 1.0.2 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| FANTASY LIFE i: The Girl Who Steals Time | `0100755017EE0000` | 1.5.0, 2.2.0 | Yes | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Farming Simulator 26: Nintendo Switch Edition | `0100D440269E8000` | 1.0.1.0 | No |  |
| FAST RMX | `01009510001CA000` | 1.0 | No |  |
| FATAL FRAME: Maiden of Black Water | `010082F015576000` | 1.0.5 | No |  |
| Fate/EXTELLA | `010053E002EA2000` | 1.0.0 | No |  |
| Fate/hollow ataraxia REMASTERED | `010070E022546000` | 1.0.2 b723 | No |  |
| Fate/Samurai Remnant | `01003AE01AA76000` | 1.3.2 | No |  |
| Fate/Samurai Remnant (Asian release) | `0100B0701AA78000` | 1.3.2 | No |  |
| Fate/Samurai Remnant (Japanese release) | `01000DA017CF0000` | 1.3.2 | No |  |
| Fate/stay night REMASTERED | `010023301E41C000` | 1.4.1 | No |  |
| Fe | `0100D2600736A000` | 1.0.0 | No |  |
| FEZ | `01008D900B984000` | 1.0.2 | No |  |
| FIFA 18 | `0100F7B002340000` | 1.0.0 | No |  |
| FIFA 19 | `0100FFA0093E8000` | 1.0.6 | No |  |
| FIFA 21 Legacy Edition | `01000A001171A000` | 1.0.7 | No |  |
| FIFA 22 Legacy Edition | `0100216014472000` | 1.0.5 | No |  |
| FIFA 23 Legacy Edition | `01001C8016B4E000` | 1.0.0, 1.0.3 | No |  |
| FINAL FANTASY (Pixel Remaster) | `01000EA014150000` | 1.2.0 | Yes | <a href="https://github.com/shamonj03"><img src="https://img.shields.io/badge/shamonj03-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="shamonj03"></a> |
| FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition | `0100CE4010AAC000` | 1.0.3 | No |  |
| FINAL FANTASY II (Pixel Remaster) | `01006B7014156000` | 1.2.0 | Yes |  |
| FINAL FANTASY III (Pixel Remaster) | `01002E2014158000` | 1.2.0 | Yes |  |
| FINAL FANTASY IV (Pixel Remaster) | `01004B301415A000` | 1.2.0 | Yes |  |
| FINAL FANTASY RESONANCE | `0100606026F12000` | 1.0.1, 1.0.2 | Yes |  |
| FINAL FANTASY RESONANCE (Asian release) | `0100B8A026F14000` | 1.0.1 | No | <a href="https://github.com/joonhyuk"><img src="https://img.shields.io/badge/joonhyuk-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="joonhyuk"></a> |
| FINAL FANTASY TACTICS - The Ivalice Chronicles | `010038B015560000` | 1.2.0, 1.4.0, 1.5.0, 1.5.1 | No |  |
| FINAL FANTASY V | `0100AA201415C000` | 1.2.0_5 | Yes |  |
| FINAL FANTASY VI | `0100AA001415E000` | 1.2.1_5 | Yes |  |
| FINAL FANTASY VIII Remastered | `01008B900DC0A000` | 1.0.1_5 | No |  |
| FINAL FANTASY X/X-2 HD Remaster | `0100BC300CB48000` | 1.0.0 | Yes |  |
| FINAL FANTASY X/X-2 HD Remaster | `0100B3600AE9A000` | 1.0.0 | No |  |
| FINAL FANTASY XII THE ZODIAC AGE | `0100EB100AB42000` | 1.1.0 | No | <a href="https://github.com/shamonj03"><img src="https://img.shields.io/badge/shamonj03-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="shamonj03"></a> |
| Fire Emblem Engage | `0100A6301214E000` | 2.0.0 | Yes |  |
| Fire Emblem Warriors | `0100F15003E64000` | 1.5.0 | No |  |
| Fire Emblem Warriors | `0100EAE003A5A000` | 5.0.0 | No |  |
| Fire Emblem Warriors: Three Hopes | `010071F0143EA000` | 1.0.2 | No |  |
| Fire Emblem Warriors: Three Hopes | `0100EE40143B6000` | 1.0.2 | No |  |
| Fire Emblem: Three Houses | `010055D009F78000` | 1.2.0 | Yes |  |
| Firewatch | `0100AC300919A000` | 1.0.0 | No |  |
| Fit Boxing 3 | `0100AC101BFA2000` | 1.3.0 | No |  |
| Five Nights at Freddy's: Help Wanted 2 | `010032F01F7CC000` | 0.3 | No |  |
| Five Nights at Freddy's: Into the Pit | `010015F01C8EC000` | 1.0.15 | No |  |
| Five Nights at Freddy's: Security Breach | `01009060193C4000` | 0.5 | No |  |
| Flight Simulator 2026 | `01001BE027AC2000` | 1.0.1 | No |  |
| FM24 Touch | `01008B101B87A000` | 1.0.1 | No |  |
| Football Manager 26 Touch | `0100D4A023450000` | 1.0.2 | No |  |
| Game Boy – Nintendo Classics | `0100C62011050000` | 3.1.0 | No |  |
| Game Boy Advance – Nintendo Classics | `010012F017576000` | 3.2.0 | No |  |
| Gas Guzzlers Extreme | `0100366013DA8000` | 1.8.0.210801, 1.8.0.210919 | No |  |
| Ghost Song | `010096801809A000` | 1.2.12b | No |  |
| Ghost Trick: Phantom Detective | `010029B018432000` | 1.0.0 | No |  |
| GIRLS MADE PUDDING | `0100D11022B68000` | 1.3.0 | No |  |
| GIRLS und PANZER Dream Tank Match DX | `01006DD00CC96000` | 1.0.1 | No |  |
| Gloomhaven | `010035E0184E2000` | 1.0.7.0 | No |  |
| GOD EATER 3 | `01001C700873E000` | 2.5.1, 2.1.0 | No |  |
| Godzilla: Destroy All Monsters Melee Remastered | `0100A00026D70000` | 1.0.2 | No |  |
| Golf Story | `0100779004172000` | 1.0.1 | No |  |
| Good Job! | `0100B0500FE4E000` | 1.0.0 | No |  |
| Grammarian LTD | `0100687019644000` | 1.0.0 | No |  |
| Grand Theft Auto III – The Definitive Edition | `0100C3C012718000` | 1.0.8 | No |  |
| Grand Theft Auto: San Andreas – The Definitive Edition | `010065A014024000` | 1.0.8 | No |  |
| Grand Theft Auto: Vice City – The Definitive Edition | `0100182014022000` | 1.0.8 | No |  |
| GRANDIA II HD Remaster | `0100E0600BBC8002` | 1.01.19 | No |  |
| Graveyard Keeper | `0100B6800B5C8000` | 1.0.0.4633 | No |  |
| Graveyard Keeper (another edition) | `010033900F308000` | v196608 | No |  |
| Graveyard Keeper 2 | `0100005027A18000` | 1.0.4, 1.0.5 | No |  |
| Graze Counter GM | `0100D700189C0000` | 1.0.2 | No |  |
| Green Hell | `0100453012FEA000` | 1.0 | No |  |
| GRID Autosport | `0100DC800A602000` | 1.10.1_70328 | No |  |
| GRIME | `0100F300169B6000` | 1.3.9 | No |  |
| GRIME II | `010003402954C000` | 1.3.19000 | No |  |
| GrimGrimoire OnceMore | `0100189018E56000` | 1.0.0 | No | <a href="https://github.com/ydorb-design"><img src="https://img.shields.io/badge/ydorb--design-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ydorb-design"></a> |
| Grindstone | `0100538012496000` | 1.1.35, 1.1.36 | No |  |
| GRIS | `0100E1700C31C000` | 2.0.1 | No |  |
| GROOVE COASTER WAI WAI PARTY!!!! | `0100EB500D92E000` | 1.0.22 | No |  |
| Guilty Gear Strive | `0100AB401F136000` | 1.08 | No |  |
| GUNDAM BREAKER 4 | `010025C0145D4000` | v0 | No |  |
| GUNDAM BREAKER 4 | `010093E01CEFE000` | 1.12.0 | No |  |
| Guns Gore and Cannoli 2 | `01006D4003BCE000` | 1.0.0 | No |  |
| Hades | `0100535012974000` | 1.0.38233 | Yes |  |
| Hades II | `0100A00019DE0000` | 0.0.126424, 1.0.141667 | Yes |  |
| Hand of Fate 2 | `01003620068EA000` | 1.0.5 | No |  |
| Harvest Moon - The Winds of Anthos | `0100EAB0183F4000` | 1.4.3 | No |  |
| Harvest Moon: Echoes of Teradea | `0100839022642000` | 1.2.0 | No |  |
| HARVESTELLA | `0100521017B2A000` | 1.0.2 | No |  |
| Hatsune Miku Logic Paint S | `0100B4101459A000` | 1.2.3 | No |  |
| Hatsune Miku: Project DIVA Mega Mix | `01001CC00FA1A000` | 1.0.6 | No |  |
| Hatsune Miku: Project DIVA MEGA39's (Japanese and Asian release) | `0100F3100DA46000` | v589824 | No |  |
| Hatsune Miku: Project DIVA MEGA39's (Korean release) | `0100BE300FF62000` | v589824 | No |  |
| Hauntii | `0100BB801B79C000` | 1.0.1 | No |  |
| Haven | `0100E2600DBAA000` | v0 | No |  |
| Hazelnut Hex | `01000CA019236000` | 1.1.0 | No |  |
| Heaven Dust | `010059100D928000` | 1.0.2 | No |  |
| Hellblade: Senua's Sacrifice | `010044500CF8E000` | 1.1.0 | No |  |
| Hello Kitty Party Land | `01001340271EC000` | 1.0.2 | No |  |
| Hermitage: Strange Case Files | `01008D10115C2000` | 1.0.0 | No |  |
| High On Life | `0100C1101EE5A000` | 1.0.5 | No |  |
| Hitman: Absolution | `010037C022390000` | 1.4_107768 | No |  |
| Hogwarts Legacy | `0100F7E00C70E000` | 1.0.5 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Hollow Knight | `0100633007D48000` | 1.5.12620 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Hollow Knight: Silksong | `010013C00E930000` | 1.0.30000, 1.0.30000b, 1.1.33182, 1.1.33404 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Honogurashi no Niwa (Village in the Shade, Japan) | `01001BA027DD8000` | 1.2.0 | No |  |
| Horizon Chase 2 | `0100001019F6E000` | 1.6.9 | No |  |
| Horizon Chase Turbo | `01009EA00B714000` | 2.1, 2.6.1 | No |  |
| HOT WHEELS UNLEASHED 2 - Turbocharged | `01001BE01908C000` | 1.0.9 | No |  |
| Hotline Miami | `0100D0E00E51E001` | 2.03 | No |  |
| Hotline Miami 2: Wrong Number | `0100D0E00E51E002` | 2.03 | No |  |
| Hyper Light Drifter - Special Edition | `01003B200B372000` | 1.3.1 | No |  |
| Hyperdimension Neptunia Unlimited | `01005A901EE3E000` | 1.03 | No |  |
| Hyrule Warriors: Age of Calamity | `01002B00111A2000` | 1.3.0, 1.4.1 | No |  |
| Hyrule Warriors: Definitive Edition | `0100AE00096EA000` | 1.0.1 | No |  |
| I am an Air Traffic Controller AIRPORT HERO Centrair 20TH ANNIVERSARY | `01004D8020468000` | 1.0.7 | No |  |
| I am an Airtraffic Controller AIRPORT HERO HANEDA ALLSTARS | `01002EE01BAE0000` | 1.0.10 | No |  |
| ibb & obb | `0100E09009600000` | 1.0.0 | No |  |
| Iconoclasts | `0100BC60099FE000` | 1.15p | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Ikaruga | `01009F20086A0000` | 1.0.2 | No |  |
| Immortals Fenyx Rising | `01004A600EC0A000` | 1.3.4 | No |  |
| Immortals Fenyx Rising (Asian release) | `01006E60131B6000` | v720896 | No |  |
| INAZUMA ELEVEN: Victory Road | `0100B36008F90000` | 7.0.0, 7.3.0 | No |  |
| inKONBINI: One Store, Many Stories | `0100DFD026430000` | 1.0.203.0 | No |  |
| Inscryption | `010027F017B12000` | 1.41.2 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| INSIDE | `0100D2D009028000` | 1.0.0, 1.0.3 | No | <a href="https://github.com/trustworthytroi"><img src="https://img.shields.io/badge/trustworthytroi-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="trustworthytroi"></a> |
| Into The Breach | `010057D00B612000` | 1.2.88 | No |  |
| Iron Meat | `0100367012A7E000` | 1.1.0 | No |  |
| Is This Seat Taken? | `0100B1F023E08000` | 1.0.1 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Islanders | `0100522014E10000` | 1.0.1 | No |  |
| ISLANDERS: New Shores | `0100522020894000` | 1.0.7 | No |  |
| Istanbul: Digital Edition | `01008E700CAAC000` | 1.2.6 | No |  |
| It Takes Two | `010092A0172E4000` | 1.0.3, 1.0.5 | No |  |
| Jack Jeanne | `010036D01937E000` | 1.0.2 | No |  |
| Japanese Rural Life Adventure | `0100ECB027316000` | 1.2.0 | No |  |
| JoJo's Bizarre Adventure: All-Star Battle R | `010017A0128C4000` | 2.3.3 | No |  |
| JoJo's Bizarre Adventure: All-Star Battle R (Asian release) | `010098A0128C6000` | v1114112 | No |  |
| JoJo's Bizarre Adventure: All-Star Battle R (Japanese release) | `01008120128C2000` | 2.3.3 | No |  |
| JUMP FORCE - Deluxe Edition | `0100183010F12000` | 1.08 | No |  |
| K-Pop Rising - Dream to Shine | `0100C9302832C000` | 1.0.6962 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| KAMEN RIDER CLIMAX SCRAMBLE | `0100BDC00A664000` | 1.2.0 | No |  |
| Kao the Kangaroo | `0100956016464000` | 1.3, 1.5 | No |  |
| Kao the Kangaroo (Japanese release) | `010077C01769C000` | v131072, v262144 | No |  |
| Katamari Damacy REROLL | `0100D7000C2C6000` | 1.2 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Katana ZERO | `010029600D56A000` | 1.0.5 | No |  |
| KEMONO FRIENDS PICROSS | `01004B100BDA2000` | 1.0.0 | No |  |
| Kemono Teatime | `010010701FB5E000` | 1.0.2 | No |  |
| Kentucky Route Zero: TV Edition | `0100327005C94000` | 1.0.4 | No |  |
| Kill la Kill The Game - IF | `0100A3F00C536000` | 1.0.0 | No |  |
| Killer Queen Black | `0100F2900B3E2000` | 1.67 | No |  |
| Killing Time: Resurrected | `010065001E400000` | 1.1.0 | No |  |
| King of Tokyo | `0100204021538000` | 1.1.5 | No |  |
| Kingdom Hearts Birth by Sleep Final Mix | `010090C022978004` | 1.0.0 | No |  |
| Kingdom Hearts Final Mix | `010090C022978001` | 1.0.0 | No |  |
| Kingdom Hearts II Final Mix | `010090C022978003` | 1.0.0 | No |  |
| Kingdom Hearts Re:Chain of Memories | `010090C022978002` | 1.0.0 | No |  |
| Kingdom Two Crowns | `01005EF003FF2000` | 2.4.3 | No |  |
| Kingdom: New Lands | `0100BD9004AB6000` | 1.3.1b | No |  |
| Kirby and the Forgotten Land | `01004D300C5AE000` | 1.1.0 | Yes | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Kirby Star Allies | `01007E3006DDA000` | 4.0.0a | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Kirby's Dream Buffet | `0100A8E016236000` | 1.0.0 | No |  |
| Kirby's Return to Dream Land Deluxe | `01006B601380E000` | 1.0.0 | Yes | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Kizuna AI - Touch the Beat! | `0100BF2019B98000` | 1.0.3 | No |  |
| Kubits Gallery | `0100D5701E874000` | 1.1.0 | No |  |
| Kynseed | `0100783020A1A000` | 1.0.0.55 | No |  |
| L.A. Noire | `0100830004FB6000` | 1.2 | No |  |
| LANGRISSERⅠ&Ⅱ | `0100BAB00E8C0000` | 1.0.0 | No |  |
| Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy – Deluxe Edition | `0100FB700D224000` | 1.0.1 | No |  |
| Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy DX+ | `0100FDB00AA80000` | 1.1.0 | No |  |
| LEGO 2K Drive | `0100739018020000` | 1.17 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| LEGO Bricktales | `0100B12017F0A000` | 1.8.73 | No |  |
| LEGO CITY UNDERCOVER | `010085500130A000` | 1.0.3 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| LEGO® CITY UNDERCOVER | `01003A30012C0000` | 1.0.2 | No |  |
| LEGO DC Super-Villains | `010070D009FEC000` | v0 | No |  |
| LEGO Harry Potter Collection | `010052A00B5D2000` | 1.0.1, 1.0.2 | No |  |
| LEGO® Horizon Adventures™ | `010073C01AF34000` | 1.4.0 | No |  |
| LEGO® Jurassic World™ | `01001C100E772000` | 1.0.1 | No |  |
| LEGO MARVEL Super Heroes | `01006F600FFC8000` | 1.0.1 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| LEGO MARVEL Super Heroes 2 | `01007690040A0000` | 1.0.7 | No |  |
| LEGO Party | `0100A760232D2000` | 1.6.62 | No |  |
| LEGO® Star Wars™: The Skywalker Saga | `010042D00D900000` | 1.10.0 | No |  |
| LEGO The Incredibles | `0100F19006E04000` | 1.0.2 | No |  |
| LEGO® Voyagers | `01005B901F8EE000` | 1.1.0 | No |  |
| Library Of Ruina | `0100E7A019246000` | 1.03 | No |  |
| Life is Strange 2 | `0100FD101186C000` | 1.1.0 | No |  |
| Life is Strange Remastered | `0100DC301186A000` | 1.0.0, 1.0.1 | No |  |
| Life is Strange: Before the Storm Remastered | `010008501186E000` | 1.0 | No |  |
| Life is Strange: Double Exposure | `0100B2301F4A8000` | 1.0.3 | No |  |
| Life is Strange: Double Exposure (Asian release) | `0100DF301FA3C000` | 1.0.3 | No |  |
| Life is Strange: True Colors | `0100500012AB4000` | 1.0.4 | No |  |
| Like Dreamer | `01003CA01952E000` | 1.0.0 | No |  |
| LIMBO | `01009C8009026000` | 1.0.3 | No |  |
| Little Nightmares | `01002FC00412C000` | 1.0.4 | No |  |
| Little Nightmares II | `010097100EDD6000` | 1.4 | No |  |
| Little Nightmares III | `010066101A55A000` | 1.2.1, 1.2.2 | No |  |
| LIVE A LIVE | `0100C29017106000` | 1.0.0, 1.0.1 | No |  |
| Live A Live | `0100CF801776C000` | 1.0.1 | No |  |
| Logic Pic | `0100ADE018E72000` | 1.1 | No |  |
| LOLLIPOP CHAINSAW RePOP | `0100DD301A686000` | 1.0.0 | No |  |
| Lonely Mountains: Downhill | `0100A0C00E0DE000` | 1.0.5 | No |  |
| Look Outside | `01004C80299B6000` | 1.0.0 | No |  |
| Lorelei and the Laser Eyes | `01009F701688E000` | 1.1.0 | No |  |
| Love Is All Around 2 | `0100D2C024D06000` | 1.16.0.223 | No |  |
| Luigi's Mansion 2 HD | `010048701995E000` | 1.0.0 | No |  |
| Luigi's Mansion 3 | `0100DCA0064A6000` | 1.4.0 | No |  |
| LUNAR Remastered Collection | `0100DCD01E9EE000` | 1.0.3 | No |  |
| LUNARiA -Virtualized Moonchild- | `010020901D47E000` | 1.0.0 | No |  |
| Lyrica | `010008000C8F6000` | 1.4.0 | No |  |
| Lyrica2 Stars align | `0100A9C0134DE000` | 1.4.0 | No |  |
| Maestro | `0100E1C0252F8000` | 1.0.4 | No |  |
| Magical Girl Witch Trials | `01006C5027060000` | 2.0.1b | No |  |
| Maid of Salvation | `01002AA026586000` | 1.1.3 | No |  |
| Manual Samuel | `0100748009A28000` | 1.0.0 | No |  |
| Mario & Luigi: Brothership | `01006D0017F7A000` | 1.0.1 | Yes | <a href="https://github.com/aaron4567891-prog"><img src="https://img.shields.io/badge/aaron4567891--prog-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="aaron4567891-prog"></a> |
| Mario & Sonic at the Olympic Games Tokyo 2020 | `010003000E146000` | 1.0.1 | No |  |
| Mario + Rabbids Kingdom Battle | `010067300059A000` | 1.9.589692 | No | <a href="https://github.com/jhuerta27"><img src="https://img.shields.io/badge/jhuerta27-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="jhuerta27"></a> |
| Mario + Rabbids® Sparks of Hope | `0100317013770000` | 1.6.2225577 | No |  |
| Mario + Rabbids® Sparks of Hope | `0100FC60185AE000` | 1.6.2 | No |  |
| Mario Golf: Super Rush | `0100C9C00E25C000` | 4.0.0 | No |  |
| Mario Kart 8 Deluxe | `0100152000022000` | 4.0.0, 4.0.1 | Yes | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Mario Party Superstars | `01006FE013472000` | 1.1.1 | No |  |
| Mario Strikers: Battle League | `010019401051C000` | 1.3.2 | No |  |
| Mario Tennis Aces | `0100BDE00862A000` | 3.1.0, 3.1.1 | No | <a href="https://github.com/virizar"><img src="https://img.shields.io/badge/virizar-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="virizar"></a> |
| Mario vs. Donkey Kong | `0100B99019412000` | 1.0.0, 1.0.1 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a><br><a href="https://github.com/Kyss007"><img src="https://img.shields.io/badge/Kyss007-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Kyss007"></a> |
| MARVEL Cosmic Invasion | `010059D020C26000` | 1.0.1, 1.10 | No |  |
| Marvel Ultimate Alliance 3: The Black Order | `010060700AC50000` | 4.0.1 | No |  |
| MARVEL vs. CAPCOM Fighting Collection: Arcade Classics | `010069301E220000` | 1.0.4 | No |  |
| Mary Skelter 2 | `01003DE00C95E000` | 1.0.4 | No |  |
| Master Detective Archives: RAIN CODE | `0100149019460000` | 1.4.0 | No |  |
| Mecha Ritz: Steel Rondo | `0100584014660000` | 1.0.0 | No |  |
| Mega Man 11 | `0100B0C0086B0000` | 1.0.1 | No |  |
| Mega Man Legacy Collection | `01002D4007AE0000` | 1.0.3 | No |  |
| Mega Man Star Force Legacy Collection | `0100C99024EDE000` | 1.0.1 | No | <a href="https://github.com/ddagent"><img src="https://img.shields.io/badge/ddagent-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ddagent"></a> |
| MEGAMAN BATTLE NETWORK LEGACY COLLECTION Vol.1 | `010038E016264000` | 1.0.2 | No |  |
| MEGAMAN BATTLE NETWORK LEGACY COLLECTION Vol.2 | `0100734016266000` | 1.0.3 | No |  |
| Melatonin | `010012301932A000` | 231013_2 | No | <a href="https://github.com/pd-phuc"><img src="https://img.shields.io/badge/pd--phuc-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="pd-phuc"></a> |
| MELTY BLOOD: TYPE LUMINA | `01001E30126A0000` | 1.4.6 | No |  |
| METAL GEAR SOLID - Master Collection Version | `0100C1301A9C2000` | 3.0.0 | No |  |
| METAL GEAR SOLID 2: Sons of Liberty - Master Collection Version | `0100A4301AA0C000` | 2.1.0 | No |  |
| METAL GEAR SOLID 4: Guns of the Patriots | `0100D0B01C4F4002` | v0, 1.4.1, 1.4.4 | No |  |
| METAL GEAR SOLID 4: Guns of the Patriots (MGS1 flashback) | `0100D0B01C4F4003` | 1.4.4 | No |  |
| METAL GEAR SOLID: Peace Walker - Master Collection Version | `010099801C4FA000` | 1.3.0 | No |  |
| METAL GEAR SOLID: Peace Walker - Master Collection Version (Japan) | `0100C6F01C4F8000` | 1.3.0 | No |  |
| Metal Slug Tactics | `0100BE6015772000` | 1.0.4 | No |  |
| Metallic Child | `01009DE014D6E000` | 1.3.0.10 | No |  |
| Metro 2033 Redux | `0100D4900E82C000` | 1.0.0 | No |  |
| Metroid Dread | `010093801237C000` | 2.1.0 | Yes |  |
| Metroid Prime 4: Beyond | `010019A01E2F2000` | 1.1.0 | No |  |
| Metroid Prime Remastered | `010012101468C000` | 1.0.0 | Yes | <a href="https://github.com/raptaml"><img src="https://img.shields.io/badge/raptaml-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="raptaml"></a> |
| Mighty Morphin Power Rangers: Rita's Rewind | `0100CAC01C2E4000` | 1.0.4, 1.0.7 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Miitopia | `01003DA010E8A000` | 1.0.0, 1.0.3 | No |  |
| Milk inside a bag of milk and Milk outside a bag of milk | `0100DBA0193F6000` | 1.0, 1.1 | No |  |
| Mina the Hollower | `0100DCD01F306000` | 1.0.0, 1.0.6 | No |  |
| Minecraft Dungeons | `01006C100EC08000` | 1.17.0.0 | No |  |
| Minecraft Dungeons II | `0100A7C01B792000` | 1.1.3.0 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Minecraft for Nintendo Switch | `0100D71004694000` | 1.26.62 | No |  |
| Minecraft Legends | `01007C6012CC8000` | 1.18.19068.0 | No |  |
| Minecraft: Nintendo Switch Edition | `01006BD001E06000` | 1.0.17 | No |  |
| Minecraft: Story Mode - Season Two | `01003EF007ABA000` | 1.0.0 | No |  |
| Minecraft: Story Mode - The Complete Adventure | `010059C002AC2000` | 1.0.0 | No |  |
| Mini Motorways | `01000D3015088000` | 1.22 | No |  |
| MIO: Memories in Orbit | `01000A001E978000` | 1.2.0.0 | No |  |
| MIYAMOTO | `0100A3E015E2C000` | 1.0.0 | No |  |
| MOBILE SUIT GUNDAM SEED BATTLE DESTINY REMASTERED | `010093C01F256000` | 1.0.0 | No |  |
| Monster Boy and the Cursed Kingdom | `01006F7001D10000` | 1.0.5 | No |  |
| Monster Hunter Rise | `0100B04011742000` | 16.0.2 | No | <a href="https://github.com/bombastompa"><img src="https://img.shields.io/badge/bombastompa-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="bombastompa"></a><br><a href="https://github.com/stiben7"><img src="https://img.shields.io/badge/stiben7-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="stiben7"></a> |
| Monster Hunter Stories | `010069301B1D4000` | 1.2.2 | No |  |
| Monster Hunter Stories 2: Wings of Ruin | `0100E21011446000` | 1.5.2, 1.6.1 | No | <a href="https://github.com/Alliance-Sky"><img src="https://img.shields.io/badge/Alliance--Sky-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Alliance-Sky"></a> |
| Monster Sanctuary | `0100A0F00DA68000` | 2.1.0 | Yes |  |
| Monster Train 2 | `010051701FB46000` | 1.1.1 | No |  |
| Monument Valley | `0100A0D02127E000` | 1.0.643 | No |  |
| Monument Valley 2 | `010078C021280000` | 1.0.385 | No |  |
| Monument Valley 3 | `0100EC70226F0000` | 1.5.20461 | No |  |
| Moomin: Midsummer Madness | `010009E0263CA000` | 1.0.4 | No |  |
| Mortal Kombat 1 | `01006560184E6000` | 1.0.0, 1.29.0 | No |  |
| Mortal Kombat 11 | `0100F2200C984000` | 1.0.26 | No |  |
| Mortal Kombat: Legacy Kollection | `01005E902232A000` | 1.0.2 | No |  |
| MotoGP 19 | `01004B800D0E8000` | 1.0.0 | No |  |
| MotoGP 20 | `01001FA00FBBC000` | 1.0.0 | No |  |
| MotoGP 24 | `010040401D564000` | 1.0.5 | No |  |
| MotoGP 25 | `01006C7021024000` | 1.0.4 | No | <a href="https://github.com/ridhanwara"><img src="https://img.shields.io/badge/ridhanwara-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ridhanwara"></a> |
| MotoGP™18 | `0100361007268000` | 1.0.0, 1.0.2 | No |  |
| Mouthwashing | `0100434022E6A000` | 1.0.3416.20.134 | No |  |
| Moving Out | `0100C4C00E73E000` | 1.0.6 | No |  |
| Moving Out 2 | `010065D018172000` | 1.3.315 | No |  |
| Muse Dash | `01008E200C5C2000` | 6.9.1 | No |  |
| MY HERO ONE'S JUSTICE | `010039000B68E000` | 1.0.3 | No |  |
| MY HERO ONE'S JUSTICE 2 | `01007E700DBF6000` | 1.1.5 | No |  |
| My Little Puppy | `01005EB0269DE000` | v0 | No |  |
| My Nonogram Waifu: Forbidden Love | `010019801C616000` | 1.0 | No |  |
| My Time at Sandrock | `0100B63016916000` | 1.4.2.0 | Yes |  |
| My Time at Sandrock (Asian release) | `0100F5101C890000` | v720896 | No |  |
| MySims | `010040601FFDE000` | 1.0.0, 1.4.643285f | No |  |
| NAMCO MUSEUM | `010002F001220000` | 1.0.2 | No |  |
| NAMCO MUSEUM ARCHIVES Vol 1 | `010084E010E18000` | 1.0.3 | No |  |
| NAMCO MUSEUM ARCHIVES Vol 2 | `0100BCE010E1A000` | 1.0.0 | No |  |
| NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO | `01003F800CF5C000` | 1.1.0 | No |  |
| NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (American release) | `010084D00CF5E000` | v131072 | No |  |
| NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (Asian release) | `010020100CF62000` | 1.1.0 | No |  |
| NARUTO SHIPPUDEN: ULTIMATE NINJA STORM 4 ROAD TO BORUTO (European release) | `01006CF00CF60000` | v196608 | No |  |
| NARUTO SHIPPUDEN: Ultimate Ninja STORM TRILOGY | `0100EC800800C000` | 1.0.0 | No |  |
| NARUTO SHIPPUDEN™: Ultimate Ninja® STORM 3 Full Burst | `01006BB00800A000` | 1.0.1 | No |  |
| NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS | `01005A20190A6000` | 1.70, 1.7.1 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (Asian release) | `0100D010190A8000` | 1.70, 1.7.1 | No |  |
| NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (Japanese release) | `0100FA10190A0000` | 1.70, 1.7.1 | No |  |
| NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (US release) | `0100D2D0190A4000` | 1.70, 1.7.1 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Natsuno-Kanata: Beyond Summer | `010032C01C4C0000` | 1.0.6 | No |  |
| NBA 2K26 | `0100CBF022E18000` | 1.03, 1.10 | No |  |
| Need For Speed™ Hot Pursuit Remastered | `010029B0118E8000` | 1.0.3 | No |  |
| NEEDY STREAMER OVERLOAD | `0100918018510000` | 1.4.0 | No |  |
| NEO: The World Ends with You | `010043B013C5C000` | 1.03 | No |  |
| Neon Abyss | `0100BAB01113A000` | 1.0.7 | No |  |
| Neon Abyss 2 | `010052002641E000` | 1.0.2 | No |  |
| Neon White | `0100B9201406A000` | 1.0.2 | No |  |
| Neptunia x SENRAN KAGURA: Ninja Wars | `01008D0016AF4000` | 1.0.0 | No |  |
| Neva | `01001D301B83A000` | 1.3.4 | No |  |
| NeverAwake | `0100DA30189CA000` | 1.2.2 | No |  |
| New Pokémon Snap | `0100F4300BF2C000` | v0, 2.0.1 | No | <a href="https://github.com/ssv0225"><img src="https://img.shields.io/badge/ssv0225-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ssv0225"></a> |
| New Super Mario Bros. U Deluxe | `0100EA80032EA000` | 1.0.2 | No |  |
| Ni no Kuni II: Revenant Kingdom | `0100BE7013E06000` | 1.10 | No |  |
| Ni no Kuni: Wrath of the White Witch | `0100E5600D446000` | 1.0.2 | No |  |
| NieR:Automata The End of YoRHa Edition | `010056B015FE8000` | 1.0.2, 1.0.3 | No |  |
| NieR:Automata The End of YoRHa Edition (Asian release) | `0100B8E016F76000` | 1.0.3 | No |  |
| Night in the Woods | `0100921006A04000` | 1.0.2 | No |  |
| Nine Sols | `0100D810170D0000` | 1.5 | No |  |
| NINJA GAIDEN Σ | `0100E2F014F46000` | 1.0.4 | No |  |
| NINJA GAIDEN Σ2 | `0100696014F4A000` | 1.0.2 | No |  |
| NINJA GAIDEN 3: Razor's Edge | `01002AF014F4C000` | 1.0.1 | No |  |
| NINJA GAIDEN 3: Razor's Edge | `0100B250133B0000` | 1.0.1 | No |  |
| NINJA GAIDEN: Ragebound | `0100781020710000` | 1.0.7 | No |  |
| Nintendo 64 – Nintendo Switch Online | `0100C9A00ECE6000` | 4.2.0 | No |  |
| Nintendo Entertainment System – Nintendo Classics | `0100D870045B6000` | 9.1.0 | No |  |
| Nintendo Switch Sports | `0100D2F00D5C0000` | 1.5.0 | No |  |
| Nintendo World Championships: NES Edition | `0100AD10185F8000` | 1.1.1 | No |  |
| No Man's Sky | `0100853015E86000` | 7.10.0 | No |  |
| No More Heroes 3 | `01007C600EB42000` | 1.1.1 | No |  |
| NOBUNAGA'S AMBITION: Awakening (Asian version) | `01007AB012872000` | 1.0.1 | No |  |
| Noctuary | `01003A10208FA000` | 1.4.1 | No |  |
| NONO ADVENTURE | `0100DC201AB0C000` | 1.0 | No |  |
| Nonogram Minimal | `0100530012364000` | 1.0.1 | No |  |
| Nonograms Prophecy | `0100FF500E738000` | 1.0.1 | No |  |
| Oceanhorn 2: Knights of the Lost Realm | `01006CB010840000` | 1.1 | No |  |
| OCTOPATH TRAVELER | `010057D006492000` | 1.0.5 | Yes | <a href="https://github.com/Alliance-Sky"><img src="https://img.shields.io/badge/Alliance--Sky-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Alliance-Sky"></a> |
| OCTOPATH TRAVELER 0 | `01005270232F2000` | 1.0.5, 1.0.6 | Yes |  |
| OCTOPATH TRAVELER 0 (Asian version) | `01001300232F4000` | 1.0.4, 1.0.5 | No |  |
| OCTOPATH TRAVELER II | `0100A3501946E000` | 1.1.1 | No | <a href="https://github.com/zelkibuilds"><img src="https://img.shields.io/badge/zelkibuilds-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zelkibuilds"></a> |
| Ōkami HD | `0100276009872000` | 1.0.0 | No | <a href="https://github.com/darth0n3"><img src="https://img.shields.io/badge/darth0n3-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="darth0n3"></a> |
| ŌKAMI HD (Japanese release) | `0100F10009870000` | 1.0.0 | No |  |
| OlliOlli World | `0100C5D01128E000` | 1.3.1b | No |  |
| OMORI | `010014E017B14000` | 1.0.4 | No |  |
| Once Upon a Katamari | `0100BDF0197C8000` | 2.0.2 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| One Piece Odyssey Deluxe Edition | `0100D9601A994000` | 1.0.0 | No |  |
| One Piece: Pirate Warriors 4 | `01008FE00E2F6000` | 1.0.0, 1.8.7 | No |  |
| ONE PIECE: Pirate Warriors 4 (Asia) | `010089C00DA6A000` | 1.8.7 | No |  |
| Ooblets | `0100BA101712A000` | 1.4.45 | No |  |
| Opus Magnum: Complete Edition | `0100BE1025DA8000` | 1.4.1 | No |  |
| OPUS: The Day We Found Earth | `010049C0075F0000` | 3.1.0 | No |  |
| Ori and the Blind Forest: Definitive Edition | `010061D00DB74000` | 1.0.2 | No | <a href="https://github.com/ltkien0105"><img src="https://img.shields.io/badge/ltkien0105-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="ltkien0105"></a> |
| Ori and the Will of the Wisps | `01008DD013200000` | 1.2.1 | No |  |
| Outbound | `0100ED9024EB8000` | v0 | No |  |
| Outer Wilds | `01003DC0144B6000` | 1.1.14, 1.1.15.1027 | No | <a href="https://github.com/murizada1"><img src="https://img.shields.io/badge/murizada1-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="murizada1"></a> |
| Outlast 2 | `0100DE70085E8000` | 1.0.0 | No |  |
| Outlast: Bundle of Terror | `01008D4007A1E000` | 1.0.1 | No |  |
| Overcooked! 2 | `01006FD0080B2000` | 1.0.19 | No |  |
| Overcooked! All You Can Eat | `0100F28011892000` | 1.0.12 | No |  |
| Overcooked! Special Edition | `01009B900401E000` | 1.1.1 | No |  |
| PAC-MAN WORLD 2 Re-PAC | `0100C2801CFB8000` | 1.0.0, 1.0.4 | No |  |
| PAC-MAN WORLD 2 Re-PAC (Japanese release) | `010065A01CFB6000` | 1.0.4 | No |  |
| Paper Mario: The Origami King | `0100A3900C3E2000` | 1.0.1 | No |  |
| Paper Mario: The Thousand-Year Door | `0100ECD018EBE000` | 1.0.1 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| PARANORMASIGHT: The Mermaid's Curse | `0100FA801DB0A000` | 1.1.1 | No |  |
| PARANORMASIGHT: The Seven Mysteries of Honjo | `01006E5019C5A000` | 1.2 | No |  |
| Patapon 1+2 Replay | `01006DC020DB8000` | v0 | No |  |
| Patrick's Parabox | `0100E44016C22000` | 1.0.1 | No |  |
| PAW Patrol Dino World | `010091B022A8A000` | 1.0.3 | No |  |
| PAW Patrol World | `0100273018D70000` | 1.0.2 | No |  |
| Peglin | `01000A101E9DA000` | 2.0.12 | No |  |
| Pentiment | `010036F01AE9E000` | 1.3.2 | No |  |
| Pepper Grinder | `0100B98019068000` | 1.0.4 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Persona 3 Portable | `0100DCD01525A000` | 1.0.2 | Yes |  |
| Persona 4 Golden | `010062B01525C000` | 1.0.2 | Yes | <a href="https://github.com/Alliance-Sky"><img src="https://img.shields.io/badge/Alliance--Sky-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Alliance-Sky"></a> |
| Persona 5 Royal | `01005CA01580E000` | 1.0.2 | Yes |  |
| Persona 5 Royal (Asia) | `01004B10157F2000` | 1.0.2 | No |  |
| Persona 5 Royal (Japanese release) | `0100B880154FC000` | v131072 | No |  |
| Persona 5 Strikers | `0100801011C3E000` | 1.0.0 | No |  |
| Persona 5 Tactica | `010087701B092000` | 1.1.0 | No |  |
| Phoenix Wright: Ace Attorney Trilogy | `0100CB000A142000` | 1.1.0 | No |  |
| Phoenotopia: Awakening | `01005E100A4F0000` | 1.3.3 | No |  |
| Phoenotopia: Awakening (another edition) | `01006EB012FEC000` | v393216 | No |  |
| Pic-a-Pix Deluxe | `01005F900416E000` | 1.20 | No |  |
| Pic-a-Pix Pieces | `010065500C980000` | 1.01 | No |  |
| Picross -LogiartGrimoire- | `010061501E5C4000` | 1.1.0 | No |  |
| PICROSS LORD OF THE NAZARICK | `010012100E8DC000` | 1.0.0 | No |  |
| PICROSS Records of The Shield Hero | `01004C602018A000` | 1.0.2 | No |  |
| PICROSS S | `0100BA0003EEA000` | 1.6.2 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S CAPCOM CLASSICS edition | `01009AD023F90000` | 1.0.1, 1.0.3 | No |  |
| PICROSS S Doraemon & F Characters edition | `01002B901FA74000` | 1.0.0 | No |  |
| PICROSS S GENESIS & Master System edition | `010089701567A000` | 1.1.0, 1.2.1 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S NAMCO LEGENDARY edition | `010015101DEF8000` | 1.0.2 | No |  |
| PICROSS S SNK CLASSICS & NEOGEO edition | `0100122023706000` | 1.0.1, 1.0.3 | No |  |
| Picross S+ | `0100D7B01AE58000` | 1.0.1 | No |  |
| PICROSS S2 | `0100C9600A88E000` | 1.5.3 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S3 | `010079200D330000` | 1.5.3 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S4 | `0100C250115DC000` | 1.4.2 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S5 | `0100AC30133EC000` | 1.3.2 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S6 | `010025901432A000` | 1.3.0, 1.3.1 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S7 | `01009B2016104000` | 1.2.0 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S8 | `01002CE017D26000` | 1.0.0 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS S9 | `010021A0197BA000` | 1.0.0, 1.0.1 | No | <a href="https://github.com/zeedif"><img src="https://img.shields.io/badge/zeedif-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zeedif"></a> |
| PICROSS X : PICBITS VS UZBOROSS | `0100F08018840000` | 1.1.0 | No |  |
| Picross™ : Juufuutei Raden™'s Guide for Pixel Museum | `01003D2020ABA000` | 1.0.3 | No |  |
| Pictooi | `0100C8B0153CE000` | 1.0 | No |  |
| PictoQuest | `010043B00E1CE000` | 1.0.7c | No |  |
| Picture Painting Puzzle 1000! | `0100A1A00C5D8000` | 1.0.2 | No |  |
| Piczle Colors | `010029600CD44000` | 1.1.0 | No |  |
| Piczle Cross Adventure | `01000EE010B40000` | 1.0.1 | No |  |
| Piczle Cross Adventure (Japanese release) | `01004E301138E000` | v131072 | No |  |
| Piczle Cross: Rune Factory | `0100147020984000` | 1.04 | No |  |
| Piczle Cross: Story of Seasons | `01003F201C5BA000` | 1.021 | No |  |
| Piczle Lines 2: Into The Puzzleverse | `01008B1019442000` | 1.03 | No |  |
| Piczle Lines DX | `01006960121A8001` | 1.0.0 | No |  |
| Piczle Lines DX 500 More Puzzles! | `01006960121A8002` | 1.0 | No |  |
| Piczle Puzzle & Watch Collection | `01001A30155B6000` | 1.01 | No |  |
| Pikmin 1 | `0100AA80194B0000` | 1.1.0 | No |  |
| Pikmin 2 | `0100D680194B2000` | 1.1.0 | No |  |
| Pikmin 3 Deluxe | `0100F4C009322000` | 1.2.0 | No |  |
| Pikmin 4 | `0100B7C00933A000` | 1.1.1, 2.0.0 | No |  |
| Pipistrello and the Cursed Yoyo | `0100D1E01FB56000` | 2.2 | No |  |
| Pixel Puzzle Makeout League | `010000E00E612000` | 1.0.3 | No |  |
| Planet of Lana | `01003AD01D316000` | 1.2.3.0 | No |  |
| Planet of Lana II | `010015401F89E000` | 1.0.3 | No |  |
| Plants vs. Zombies: Battle for Neighborville | `0100C56010FD8000` | 1.0.4 | No |  |
| Plants vs. Zombies: Replanted for Nintendo Switch™ | `01008C50239BE000` | 1.5.1 | No |  |
| Pocky & Rocky Reshrined | `01000AF015596000` | 1.0.1 | No |  |
| Pode | `01009440095FE000` | 2.0.0 | No |  |
| Pokémon Brilliant Diamond | `0100000011D90000` | 1.3.0 | Yes |  |
| Pokémon FireRed Version | `0100554023408000` | 1.0.0 | No |  |
| Pokémon LeafGreen Version | `010034D02340E000` | 1.0.0 | No |  |
| Pokémon Legends: Arceus | `01001F5010DFA000` | 1.1.1 | Yes |  |
| Pokémon Legends: Z-A | `0100F43008C44000` | 2.0.2 | Yes |  |
| Pokémon Mystery Dungeon: Rescue Team DX | `01003D200BAA2000` | 1.0.0, 1.0.2 | Yes | <a href="https://github.com/shamonj03"><img src="https://img.shields.io/badge/shamonj03-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="shamonj03"></a> |
| Pokémon Scarlet | `0100A3D008C5C000` | 4.0.0 | No |  |
| Pokémon Shield | `01008DB008C2C000` | 1.3.2 | Yes |  |
| Pokémon Shining Pearl | `010018E011D92000` | 1.3.0 | Yes |  |
| Pokémon Sword | `0100ABF008968000` | 1.3.2 | Yes |  |
| Pokémon Violet | `01008F6008C5E000` | 4.0.0 | No |  |
| Pokémon: Let's Go, Eevee! | `0100187003A36000` | 1.0.2 | No | <a href="https://github.com/fireworksordie"><img src="https://img.shields.io/badge/fireworksordie-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="fireworksordie"></a> |
| Pokémon: Let's Go, Pikachu! | `010003F003A34000` | 1.0.2 | No | <a href="https://github.com/fireworksordie"><img src="https://img.shields.io/badge/fireworksordie-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="fireworksordie"></a> |
| POKKÉN TOURNAMENT DX | `0100B3F000BE2000` | 1.3.3 | No |  |
| Portal | `01007BB017812000` | 1.0.3 | No |  |
| Portal 2 | `0100ABD01785C000` | 1.0.3 | No |  |
| PowerSlave Exhumed | `01008E100E416000` | 1.0.1624 | No |  |
| PowerWash Simulator | `0100926016012000` | 1.11.0 | No |  |
| Prince of Persia: The Lost Crown | `0100210019428000` | 1.4.2 | No |  |
| Princess Maker 2 Regeneration (Asia) | `0100D4F01ABF2000` | 1.0.1 | No |  |
| Princess Peach Showtime! | `01007A3009184000` | 1.0.0 | No |  |
| Prodeus | `0100C3A017834000` | 1.0.0.9 | No |  |
| Professor Layton and the New World of Steam | `01007E301AA90000` | 1.0.1 | No |  |
| PSYVARIAR DELTA | `0100EC100A790000` | 1.3 | No |  |
| Pummel Party | `01007BA01B9B2000` | 1.14.1i | No |  |
| Puppy Cross | `0100A2B013C4E000` | 1.0.2 | No |  |
| Puyo Puyo Tetris 2 | `010038E011940000` | 1.3.2 | No |  |
| Puyo Puyo Tetris 2 | `0100F5801190A000` | 1.3.1, 1.3.2 | No |  |
| Quake | `0100BA5012E54000` | 1.9 | No |  |
| Quake II | `010048F0195E8000` | 1.1.1 | No |  |
| R-Type Tactics I • II Cosmos | `01003A8019D74000` | 1.0.11 | No |  |
| Rabi-Ribi | `01005BF00E4DE000` | 1.2.0 | No |  |
| Raging Loop | `010020400E1C2000` | 1.0.0 | No |  |
| RAIDOU Remastered: The Mystery of the Soulless Army | `01002D601ADBA000` | 1.10 | No |  |
| Ravenswatch | `0100E6701DF4E000` | 1.20.0 | No |  |
| Rayman Legends: Definitive Edition | `01005FF002E2A000` | 1.2 | No |  |
| Re:ZERO -Starting Life in Another World- The Prophecy of the Throne | `0100D800117F4000` | 1.0.2 | No |  |
| Re:ZERO -Starting Life in Another World- The Prophecy of the Throne | `01000B20117B8000` | 1.0.0 | No |  |
| Red Dead Redemption | `01007820196A6000` | 1.0.7 | No |  |
| Refunct | `01007A800D520000` | 11.1 | No |  |
| Remothered: Broken Porcelain | `0100FBD00F5F6000` | v589824 | No |  |
| Remothered: Broken Porcelain (Asian release) | `01000E10133B2000` | v196608 | No |  |
| Remothered: Broken Porcelain (Japanese release) | `01000DF01234A000` | v262144 | No |  |
| Resident Evil | `010050F00BC1A000` | 1.0.0 | No |  |
| Resident Evil 0 HD Remaster | `010097000BC10000` | 1.0.0 | No |  |
| Resident Evil 4 | `010099A00BC1E000` | 131072 | Yes |  |
| Resident Evil 5 | `010018100CD46000` | 1.0.3 | No |  |
| Resident Evil 6 | `01002A000CD48000` | 2.0.0 | No | <a href="https://github.com/aldotms89"><img src="https://img.shields.io/badge/aldotms89-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="aldotms89"></a> |
| Resident Evil Revelations | `0100643002136000` | 1.0.1 | No |  |
| Return of the Obra Dinn | `010032E00E6E2000` | 1.0.1 | No |  |
| Return to Monkey Island | `010021101831E000` | 1.1.1a | No |  |
| Réussir : Code de la route | `0100EA300DE6E000` | 1.0.1 | No |  |
| Rhythm Heaven Groove | `0100D9F01D474000` | 1.0.0 | Yes | <a href="https://github.com/Coolaaron88"><img src="https://img.shields.io/badge/Coolaaron88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Coolaaron88"></a> |
| RichMan 10 | `0100C1E01666E000` | 1.0.0 | No |  |
| Richman 4 Fun | `010068B0185E8000` | 1.8 | No |  |
| RichMan11 | `0100ACB0187C0000` | 1.0.7 | No |  |
| Risk of Rain | `0100AAA00ACBE000` | 1.0.3 | No |  |
| Risk of Rain 2 | `010076D00E4BA000` | 1.4.1 | No |  |
| Risk of Rain Returns | `0100D1801A0F4000` | 1.0.5 | No |  |
| RIVE: Ultimate Edition | `010069C00401A000` | 1.22 | No |  |
| River City Girls 2 | `0100026016320000` | 1.1.2 | No |  |
| River City: Rival Showdown | `0100C0401921A000` | 1.0.4 | No |  |
| Road 96 | `010031B0145B4000` | 1.05 | No |  |
| Rogue Legacy | `010056500AD50000` | 1.0.1 | No |  |
| Rogue Legacy 2 | `01007DA0134C0000` | 1.2.2 | No |  |
| Rogue Robots | `0100F3B010F56000` | 1.0.1 | No |  |
| Roguebook | `0100A4B012D72000` | 1.2.0 | No |  |
| ROMANCE OF THE THREE KINGDOMS 8 REMAKE | `0100C2A01A730000` | 1.1.3 | No |  |
| ROMANCE OF THE THREE KINGDOMS 8 REMAKE (Asia) | `010019D01D736000` | 1.1.3 | No |  |
| Romance of the Three Kingdoms XIV with Power Up Kit (KR) | `01006C5012DCE000` | 1.0.8 | No |  |
| ROMANCE OF THE THREE KINGDOMS XIV: Diplomacy and Strategy Expansion Pack | `0100ED7012DB2000` | 1.0.10 | No |  |
| ROMANCE OF THE THREE KINGDOMS XIV: Diplomacy and Strategy Expansion Pack Bundle (Asian version) | `0100CD4012DCA000` | 1.1.1 | No |  |
| Romancing SaGa 2: Revenge of the Seven | `010045301B86C000` | 1.1.0 | No |  |
| Romancing SaGa 2: Revenge of the Seven | `0100B3701E718000` | 1.1.0 | No |  |
| Romancing SaGa 3 | `0100D0400D27A000` | 1.0.2 | No |  |
| Roots of Pacha | `010091801BF70000` | 1.3.2.0 | No |  |
| Rue Valley | `0100B5D0238B4000` | 1.0.0 | No |  |
| Rune Factory 3 Special | `0100E000191B4000` | 1.0.4 | No |  |
| Rune Factory 3 Special | `0100D440196AC000` | 1.0.3 | No |  |
| Rune Factory 4 Special | `010051D00E3A4000` | 1.0.1 | No |  |
| Rune Factory 5 | `01002F7013224000` | 1.0.2 | No |  |
| Rune Factory: Guardians of Azuma | `01003AF0200B0000` | 1.1.4 | No |  |
| Rune Factory: Guardians of Azuma (another edition) | `010022A02008C000` | 1.1.4 | No |  |
| Rune Factory: Guardians of Azuma (Japanese release) | `0100CFB01CDCE000` | 1.1.4 | No |  |
| S.T.A.L.K.E.R.: Call of Prypiat | `010008E01E32A000` | 1.0.3 | No |  |
| Sakuna: Of Rice and Ruin | `0100B1400E8FE000` | 1.0.9 | No |  |
| Sakuna: Of Rice and Ruin (Asian release) | `0100008011882000` | 1.0.9 | No |  |
| Sakuna: Of Rice and Ruin (European release) | `0100B1500EF32000` | 1.0.9 | No |  |
| Sakuna: Of Rice and Ruin (Korean release) | `0100D82012300000` | 1.0.9 | No |  |
| Sally Face | `0100BBF0122B4000` | 1.5.50 | No |  |
| Salt and Sanctuary | `0100D250083B4000` | 1.0.0, 1.0.3 | No |  |
| Sam & Max Save the World | `0100CD301354E000` | 1.0.0, 2.2.0 | No |  |
| Sam & Max: Beyond Time and Space | `0100855015500000` | 1.0.0, 2.0.0 | No |  |
| Sam & Max: The Devil's Playhouse | `0100D5501857E000` | 1.8.0 | No |  |
| Samurai Jack: Battle Through Time | `01006C600E46E000` | 1.0.0, 1.0.3 | No |  |
| SAMURAI MAIDEN | `01003CE018AF6000` | 1.60 | No |  |
| Samurai Warriors 5 | `0100B28014132000` | v196608 | No |  |
| SANABI | `01000AA018F24000` | 1.0.11 | No |  |
| Sayonara Wild Hearts | `010010A00A95E000` | 1.3.3 | No |  |
| Scott Pilgrim vs. The World: The Game | `0100394011C30000` | v196608 | No |  |
| SD GUNDAM BATTLE ALLIANCE | `010080001783A000` | 1.4.0 | No |  |
| SD GUNDAM BATTLE ALLIANCE | `01002BE016054000` | 1.0.1 | No |  |
| SD GUNDAM G GENERATION CROSS RAYS | `010055700CEA8000` | 1.6.3 | No |  |
| Sea of Stars | `01008C0016544000` | 1.0.45861, 2.0.59001, 3.0.60151 | Yes | <a href="https://github.com/Alliance-Sky"><img src="https://img.shields.io/badge/Alliance--Sky-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Alliance-Sky"></a> |
| SEGA AGES OUTRUN | `0100D4D00AC62000` | 1.1.0 | No |  |
| SEGA AGES Virtua Racing | `010054400D2E6000` | 1.1.0 | No |  |
| SEGA Genesis – Nintendo Switch Online | `0100B3C014BDA000` | 3.1.1 | No |  |
| Sega Mega Drive Classics | `0100F7300B24E000` | 1.0.2 | No |  |
| Senren * Banka | `01005F80166FA000` | v327680 | No |  |
| Shadow Labyrinth | `0100B4001E0E6000` | 1.1.0 | No |  |
| Shadowrun Returns | `0100371013B3E000` | 1.3.0 | No |  |
| Shadowrun: Dragonfall - Director's Cut | `01008310154C4000` | 1.3.0 | No |  |
| Shadowrun: Hong Kong - Extended Edition | `0100C610154CA000` | 1.3.0 | No |  |
| Shadowverse: Champion's Battle | `01003B90136DA000` | 1.3.0 | No |  |
| Shady Part of Me | `0100820013612000` | 0.3 | No |  |
| Shantae Advance: Risky Revolution | `010031101D400000` | 1.0.925387 | No |  |
| Shantae: Half-Genie Hero | `0100AE0003424000` | 1.0.5 | No |  |
| Shantae: Risky's Revenge - Director's Cut | `0100ADA012370000` | 1.01 | No |  |
| Shin chan: Me and the Professor on Summer Vacation -The Endless Seven-Day Journey- | `01005F0017566000` | 1.0.0 | No |  |
| Shin chan: Shiro and the Coal Town | `010049901D704000` | 1.0.1, 1.0.2 | No |  |
| Shin Megami Tensei III Nocturne HD Remaster | `01003B0012DC2000` | 1.0.3 | No |  |
| SHIN MEGAMI TENSEI V | `010063B012DC6000` | 1.0.2 | No |  |
| SHIN MEGAMI TENSEI V: Vengeance | `010069C01AB82000` | 1.0.3 | No |  |
| SHIN MEGAMI TENSEI V: Vengeance (Asian release) | `0100FD401AB0E000` | 1.0.3 | No |  |
| Shin Sangoku Musou 7 with Moushouden DX | `01009D600CA88000` | 1.0.0 | No |  |
| SHINOBI: Art of Vengeance | `010046701B488000` | 1.21 | No |  |
| Shovel Knight Dig | `0100B62017E68000` | 2.0.3 | No |  |
| Shovel Knight: Treasure Trove | `010057D0021E8000` | 4.2 | No |  |
| Shrek 2 Remastered | `01000750246F0000` | 1.0.2 | No |  |
| Sid Meier's Civilization VI | `010044500C182000` | 1.2.19 | No |  |
| Sid Meier's Civilization VII | `0100C3601518C000` | 1.5.1 | No |  |
| Sifu | `01007B5017A12000` | 0.1 | No |  |
| SIGNALIS | `0100307018934000` | 1.4 | No |  |
| Silver Pines | `0100D5B026844000` | 1.0.0, 1.0.2 | No |  |
| Sixtar Gate: STARTRAIL | `0100D29019BE4000` | 1.0.018 | No |  |
| Skul: The Hero Slayer | `0100ACF013E9A000` | 1.9.2 | No |  |
| Sky Force Reloaded | `01006FE005B6E000` | 1.1.1 | No |  |
| Slay the Spire | `010026300BA4A000` | 1.0 | No |  |
| Slots & Daggers | `0100A23026CF6000` | 1.0.2 | No |  |
| Sniper Elite 4 | `010007B010FCC000` | 1.3 | No |  |
| Sniper Elite 4 (Asian release) | `0100C11012C68000` | v131072 | No |  |
| SnowRunner | `0100FBD013AB6000` | 1.0.42 | No |  |
| SnowRunner (Japanese release) | `01003310159F8000` | v2162688 | No |  |
| SONIC FORCES | `0100111004460000` | 1.1.0 | No |  |
| SONIC FORCES | `01001270012B6000` | 1.1.0 | No |  |
| Sonic Frontiers | `01004AD014BF0000` | 1.4.1 | No |  |
| Sonic Mania | `01009AA000FAA000` | 1.04 | No |  |
| Sonic Origins | `01009FB016286000` | 2.0.2 | No |  |
| SONIC PICO PARK | `0100A1A029580000` | 1.0.1a | No |  |
| Sonic Racing CrossWorlds | `01006E001823C000` | 2.00 | Yes |  |
| Sonic Superstars | `01008F701C074000` | 1.1.8 | No |  |
| SONIC X SHADOW GENERATIONS | `01005EA01C0FC000` | 1.1.0 | No |  |
| Sophstar | `01000EF0185BE000` | 1.0.1 | No |  |
| South Park: The Fractured but Whole | `01008F2005154000` | 1.05 | No |  |
| South Park: The Stick of Truth | `010095300B6A4000` | 1.01 | No |  |
| South Park™: The Stick Of Truth™ | `010043600B6A6000` | 1.0.0 | No |  |
| Space Marshals 3 | `0100FC10159EC000` | 1.0.0 | No |  |
| SpeedRunners | `0100C8B00C4AE000` | 1.0.0 | No |  |
| SpeedRunners 2: King of Speed | `01004CC023582000` | 1.2.0 | No |  |
| Spelunker HD Deluxe | `010042B015582000` | 1.0.0 | No |  |
| Spelunky | `0100710013ABA000` | 1.0.5 | No |  |
| Spiritfarer | `0100BD400DC52000` | 1.14 | No |  |
| Splatoon 2 | `01003BC0000A0000` | 5.5.2 | No |  |
| Splatoon 2 (Europe) | `0100F8F0000A2000` | 5.5.2 | No |  |
| Splatoon 2 (Japanese release) | `01003C700009C000` | 5.5.2 | No |  |
| Splatoon 3 | `0100C2500FC20000` | 12.0.1 | No |  |
| SpongeBob SquarePants: The Cosmic Shake | `01009FB0172F4000` | 1.0.7 | No |  |
| SpongeBob SquarePants: Titans of the Tide | `0100A0902789A000` | 1.4.0 | No |  |
| SPY×ANYA: Operation Memories | `010089B01AB44000` | 1.0.1 | No | <a href="https://github.com/nomnomab"><img src="https://img.shields.io/badge/nomnomab-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="nomnomab"></a> |
| Spyro Reignited Trilogy | `010077B00E046000` | 1.01 | No |  |
| Squeakross: Home Squeak Home | `0100E1D01EB2E000` | 1.2 | No |  |
| Stacklands | `01008B701BEE8000` | 1.4.2.0 | No |  |
| STAR OCEAN First Departure R | `0100EBF00E702000` | 1.0.0 | No |  |
| Star Ocean The Second Story R | `010065301A2E0000` | 1.1.0 | Yes |  |
| Star Overdrive | `010047E01EA24000` | base | No |  |
| Star Wars: Dark Forces Remaster | `010082501B6E4000` | 1.0.4 | No |  |
| Star Wars: Knights of the Old Republic | `0100854015868000` | 1.0.3 | No |  |
| STAR WARS: The Force Unleashed | `0100153014544000` | 1.0.4 | No |  |
| STAR WARS™: Battlefront Classic Collection | `010040701B948000` | 1.0.4 | No |  |
| Stardew Valley | `0100E65002BB8000` | 1.6.15.13 | No |  |
| Starlink: Battle for Atlas | `01002CC003FE6000` | 1.0.6 | No |  |
| StarVaders | `0100F57028F40000` | 1.0.3 | No |  |
| SteamWorld Dig | `01009320084A4000` | 1.12.0 | No |  |
| SteamWorld Dig 2 | `0100CA9002322000` | 4.1.1 | No |  |
| SteamWorld Heist II | `010089C01E9CA000` | 1.5.1 | No |  |
| SteamWorld Heist: Ultimate Edition | `010016100A186000` | 2.2.1 | No |  |
| STEINS;GATE RE:BOOT | `01008BC024FDE000` | 1.0.3, 1.0.4 | No | <a href="https://github.com/skyhong2002"><img src="https://img.shields.io/badge/skyhong2002-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="skyhong2002"></a> |
| Stella of The End | `01007200201C8000` | 1.0.0 | No |  |
| Steven Universe: Save the Light | `010008C00B2F2000` | 1.0.2 | No | <a href="https://github.com/JosiahHumphrey"><img src="https://img.shields.io/badge/JosiahHumphrey-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="JosiahHumphrey"></a> |
| Steven Universe: Unleash the Light | `0100599012F08000` | 4.0.2 | No | <a href="https://github.com/JosiahHumphrey"><img src="https://img.shields.io/badge/JosiahHumphrey-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="JosiahHumphrey"></a> |
| stitch. | `010025801CEA8000` | 1.2 | No |  |
| Storm Boy | `010040D00BCF4000` | 1.0.0 | No |  |
| Story of Seasons: A Wonderful Life | `010076801929A000` | 1.0.2 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Story of Seasons: Friends of Mineral Town | `0100ED400EEC2000` | 1.0.5 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| STORY OF SEASONS: Grand Bazaar | `0100DAE01E4C8000` | v655360 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| STORY OF SEASONS: Pioneers of Olive Town | `010082E012A84000` | 1.1.0 | No |  |
| Stranded Deep | `01004F4014C62000` | 1.03 | No |  |
| Stray | `010075101EF84000` | 1.0.0, 1.6.0 | No | <a href="https://github.com/dnyan007"><img src="https://img.shields.io/badge/dnyan007-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="dnyan007"></a> |
| Streets of Rage 4 | `0100EC9010258000` | 1.0.9 | No |  |
| Streets of Rage 4 (another edition) | `0100AC0012068000` | v327680 | No |  |
| Subnautica | `0100429011144000` | 1.23.83358 | No |  |
| Subnautica: Below Zero | `010014C011146000` | 1.23.55063 | No |  |
| Suika Game | `0100800015926000` | 2.4.3 | No |  |
| Suika Game Planet | `0100D3D02477A000` | 1.0.2 | No |  |
| Suikoden I&II HD Remaster | `01004BD017080000` | 1.0.3 | No |  |
| Summer Pockets REFLECTION BLUE | `0100273013ECA000` | 1.0.1 | No |  |
| Sunless Sea: Zubmariner Edition | `01005A700ECF8000` | 1.0.0.6 | No |  |
| SUPER BOMBERMAN R 2 | `0100B87017D94000` | 1.3.1, 1.3.2 | No |  |
| Super Mario 3D All-Stars | `010049900F546000` | 1.1.4 | No |  |
| Super Mario 3D World + Bowser's Fury | `010028600EBDA000` | 1.1.0, 1.2.2 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Super Mario Bros. 35 | `0100277011F1A000` | 1.0.2 | No |  |
| Super Mario Bros. Wonder | `010015100B514000` | 1.2.0, 1.2.1 | Yes |  |
| Super Mario Galaxy | `010099C022B96000` | 1.3.1 | No |  |
| Super Mario Galaxy 2 | `0100FD8022DAA000` | 1.4.0 | No |  |
| Super Mario Maker 2 | `01009B90006DC000` | 3.0.3 | No |  |
| Super Mario Odyssey | `0100000000010000` | 1.3.0, 1.4.1 | Yes |  |
| Super Mario Party | `010036B0034E4000` | 1.1.0 | No |  |
| Super Mario Party Jamboree | `0100965017338000` | 2.3.0, 2.4.0 | No |  |
| Super Mario RPG | `0100BC0018138000` | 1.0.1 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Super Meat Boy | `01004F8006A78000` | 1.0.0 | No |  |
| Super Monkey Ball Banana Mania | `010001701248C000` | 1.0.4 | No |  |
| Super Monkey Ball Banana Rumble | `010031F019294000` | 2.20 | No |  |
| Super Nintendo Entertainment System – Nintendo Classics | `01008D300C50C000` | 6.0.0 | No |  |
| SUPER ROBOT WARS 30 | `010022201229A000` | 1.2.3 | No |  |
| SUPER ROBOT WARS 30 (Korean version) | `0100ECB0129BE000` | 1.2.3 | No |  |
| SUPER ROBOT WARS T | `01006C900CC60000` | 1.0.5 | No |  |
| SUPER ROBOT WARS T (Japanese release) | `0100DC400CC5C000` | v262144 | No |  |
| SUPER ROBOT WARS T Premium Anime Song & Sound Edition (Japanese release) | `01002C300CC5E000` | v262144 | No |  |
| SUPER ROBOT WARS V | `0100CA400E300000` | 1.0.2 | No |  |
| SUPER ROBOT WARS V Premium Anime Song & Sound Edition (Japanese release) | `0100A3A00E302000` | 1.0.2 | No |  |
| SUPER ROBOT WARS X | `010026800E304000` | 1.0.1 | No |  |
| SUPER ROBOT WARS X Premium Anime Song & Sound Edition (Japanese release) | `0100EDF00E306000` | 1.0.1 | No |  |
| SUPER ROBOT WARS Y | `010063301BD50000` | 1.4.1 | No |  |
| Super Smash Bros. Ultimate | `01006A800016E000` | 13.0.5 | No | <a href="https://github.com/bryan-era24"><img src="https://img.shields.io/badge/bryan--era24-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="bryan-era24"></a> |
| Super Woden Rally Edge | `010066C027434000` | 1.0.0 | No |  |
| SWORD ART ONLINE Fractured Daydream | `0100478018A0E000` | 1.5.0.0 | No |  |
| SWORD ART ONLINE Fractured Daydream (Japanese release) | `010009D018A06000` | 1.5.0.0 | No |  |
| System Shock 2: 25th Anniversary Remaster | `0100CD901E498000` | 1.3.0 | No |  |
| Tactics Ogre: Reborn | `0100E12013C1A000` | 1.0.7 | No |  |
| Taiko no Tatsujin: Drum 'n' Fun! | `01002C000B552000` | 1.4.12 | No |  |
| Taiko no Tatsujin: Rhythm Festival | `0100BCA0135A0000` | 7.0.0 | No |  |
| Taiko no Tatsujin: Rhythm Festival | `01006B0016AD6000` | 7.0.0 | No |  |
| Taiko Risshiden V DX | `0100346017304000` | 1.1.1, v196608 | No |  |
| Tale of Immortal | `0100FB701C48C000` | 1.0.9 | No |  |
| Tales from the Borderlands | `0100F0C011A68000` | 1.0.0 | No |  |
| Tales of Berseria Remastered | `0100C2801F22C000` | 1.0.5 | No |  |
| Tales of Berseria Remastered (Asian version) | `01003FD01F22E000` | 1.0.5 | No |  |
| Tales of Berseria Remastered (Japanese release) | `0100E0D01F224000` | 1.0.5 | No |  |
| Tales of Eternia Remastered | `010006E0230AC000` | 2.1.0 | No |  |
| Tales of Vesperia: Definitive Edition | `01002C0008E52000` | 1.0.2 | No |  |
| TANUKI: Pon's Summer | `0100AC602974E000` | 1.0.28494.20.29 | No |  |
| Tape to Tape | `0100D830204E0000` | 1.0.0 | No |  |
| Taxi Chaos 2 | `0100FDE0228C6000` | 1.0.5 | No |  |
| Team Sonic Racing | `010092B0091D0000` | 1.0.3 | No |  |
| Teenage Mutant Ninja Turtles: Shredder's Revenge | `0100BB8017F24000` | 1.0.0 | No |  |
| Teenage Mutant Ninja Turtles: Shredder's Revenge | `0100FE701475A000` | 1.0.9 | No |  |
| Teenage Mutant Ninja Turtles: Splintered Fate | `01005CF01E784000` | 2.1.1 | No |  |
| Terminator 2D: NO FATE | `0100B51020B68000` | 1.0.4 | No |  |
| Terraria | `0100E46006708000` | 4.6.0 | No |  |
| TetherGeist | `0100B05026436000` | 1.0.8 | No |  |
| Tetris Effect: Connected | `0100DE501433A000` | 2.0.2.2 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| Tetris® Forever | `0100FAA020246000` | 1.0.7 | No |  |
| The Binding of Isaac: Afterbirth+ | `010021C000B6A000` | 1.7.9b | Yes |  |
| The Binding of Isaac: Rebirth | `01009BC00C38A000` | 1.0 | No |  |
| The Case of the Golden Idol | `0100D1C01B5B6000` | 1.0.4 | No |  |
| The Cosmic Wheel Sisterhood | `010013401ABDC000` | 1.1.1 | No |  |
| The DioField Chronicle | `010032B015D66000` | 1.2.0 | No |  |
| The Elder Scrolls V: Skyrim | `01000A10041EA000` | 1.1.404.0 | No |  |
| The Elder Scrolls V: Skyrim (Japanese release) | `010028D005A3C000` | 1.1.404.0 | No |  |
| The Expanse: A Telltale Series - Deluxe Edition | `01001DD020796000` | 1.0.0 | No |  |
| The Game Of Life 2 | `0100B620139D8000` | 1.0.2 | No |  |
| the Game Of Life for Nintendo Switch | `010012B020FDA000` | 1.1.1 | No |  |
| The Great Ace Attorney Chronicles | `010036E00FB20000` | 1.0.0 | No |  |
| The Great Ace Attorney Chronicles (CN) | `0100D7F00FAAA000` | 1.0.0(CN1.3) | No |  |
| The Hong Kong Massacre | `01001950137D8000` | 1.0.1 | No |  |
| The House in Fata Morgana - Dreams of the Revenants Edition | `010016101100A000` | 1.0.0 | No |  |
| THE HOUSE OF THE DEAD 2: Remake | `01007A3024D10000` | 1.0.0, 1.0.2 | No | <a href="https://github.com/Sed-El"><img src="https://img.shields.io/badge/Sed--El-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Sed-El"></a> |
| THE HOUSE OF THE DEAD: Remake | `010088401495E000` | 1.0.0, 1.1.0 | No | <a href="https://github.com/Sed-El"><img src="https://img.shields.io/badge/Sed--El-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Sed-El"></a> |
| The Hundred Line -Last Defense Academy- | `010093C0215B4000` | 1.2.1 | No | <a href="https://github.com/buinghia98"><img src="https://img.shields.io/badge/buinghia98-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="buinghia98"></a> |
| The Hundred Line -Last Defense Academy- (another edition) | `0100748021808000` | v524288 | No |  |
| The Hundred Line -Last Defense Academy- (Asian release) | `0100D9D021782000` | v524288 | No |  |
| The Hundred Line -Last Defense Academy- (Japanese release) | `010079C01CFA6000` | v524288 | No |  |
| The Invincible | `01001C70249B8000` | 1.0.0 | No |  |
| The Journey Down Trilogy | `01008EF00C900000` | 1.0.0 | No |  |
| THE KING OF FIGHTERS XIII GLOBAL MATCH | `0100DC701A388000` | 1.0.3 | No |  |
| The Last Campfire | `0100449011506000` | 1.0.5 | No |  |
| THE LAST REMNANT Remastered | `0100AC800D022000` | 1.0.1 | No |  |
| The Legend of Heroes: Trails beyond the Horizon | `01007B102141A000` | 1.0.6 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| The Legend of Heroes: Trails from Zero | `01001920156C2000` | 1.5.8 | No |  |
| The Legend of Heroes: Trails into Reverie | `01008CB0156BC000` | 1.0.4 | No |  |
| The Legend of Heroes: Trails through Daybreak | `010040C01D248000` | 1.0.1 | No |  |
| The Legend of Heroes: Trails through Daybreak II | `0100F6701FED4000` | 1.0.0 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| The Legend of Heroes: Trails to Azure | `0100FBE015910000` | 1.2.8 | No |  |
| The Legend of Zelda: Breath of the Wild | `01007EF00011E000` | 1.6.0, 1.9.0 | Yes |  |
| The Legend of Zelda: Echoes of Wisdom | `01008CF01BAAC000` | 1.1.0 | Yes |  |
| The Legend of Zelda: Link's Awakening | `01006BB00C6F0000` | 1.1.0 | Yes |  |
| The Legend of Zelda: Skyward Sword HD | `01002DA013484000` | 1.0.1 | Yes |  |
| The Legend of Zelda: Tears of the Kingdom | `0100F2C0115B6000` | 1.4.3 | Yes |  |
| The LEGO® NINJAGO® Movie Video Game | `01000CE002072000` | 1.0.0 | No |  |
| The LEGO® NINJAGO® Movie Video Game | `01007FC00206E000` | 1.0.2 | No |  |
| The Messenger | `0100DC300AC78000` | 2.0.3 | No |  |
| The Mortuary Assistant | `010068201A48C000` | 1.0.8 | No |  |
| The Mummy Demastered | `0100496004194000` | 1.0.2 | No |  |
| The Outer Worlds | `0100626011656000` | 1.0.5 | No |  |
| The Patrick Star Game | `01008AF01AD22000` | 1.0.1 | No |  |
| The Plucky Squire | `01006BD018B54000` | 1.0.8 | No |  |
| The Pyraplex | `0100BBD00D9D6000` | 2.22 | No |  |
| The Rise of the Golden Idol | `01009F301D746000` | 1.5.0, 1.15.0 | No |  |
| The Rogue Prince of Persia | `01008D9022462000` | 1.1.0 | No |  |
| The Room | `010079400BEE0000` | 1.1 | No |  |
| The Room 2 | `0100665017A3A000` | 1.0.0 | No |  |
| The Room 4: Old Sins | `0100016028148000` | 1.00 | No |  |
| The Room Three | `010048B026AE8000` | 1.00 | No |  |
| The Smurfs Mission Vileaf | `010040A01407E000` | 1.0.19.1 | No |  |
| The Sokoban | `01003B4015BE4000` | 1.0.0 | No |  |
| The Stanley Parable: Ultra Deluxe | `010029300E5C4000` | 1.10 | No |  |
| The Stretchers | `0100AA400A238000` | 1.0.0 | No |  |
| The Talos Principle | `010092A00D43C000` | 1.0.2 | No |  |
| The Walking Dead: The Complete First Season | `010029200B6AA000` | 1.0.1 | No |  |
| The Walking Dead: The Final Season | `010060F00AA70000` | 1.0.3 | No |  |
| The War of Genesis: Remnants of Gray | `0100276019E96000` | 1.0.0, 1.1.0 | No |  |
| The Witcher 3: Wild Hunt | `0100E67012924000` | 4.04b | Yes |  |
| The Witcher 3: Wild Hunt — Complete Edition | `01003D100E9C6000` | 4.04b, 4.05 | No |  |
| The Witcher 3: Wild Hunt — Complete Edition | `0100A0800E9C4000` | 4.04b | No |  |
| The Witcher 3: Wild Hunt — Complete Edition | `010019C00E9CC000` | 4.04d | No |  |
| The Wolf Among Us Remastered | `0100E000276F6000` | 1.0.0, 1.0.1 | No |  |
| The Wonderful 101: Remastered | `0100B1300FF08000` | 1.1.0 | No |  |
| The World Ends with You -Final Remix- | `0100C1500B82E000` | 1.0.0 | No |  |
| THEATRHYTHM FINAL BAR LINE | `010081B01777C000` | 1.0.5 | No |  |
| There Is No Game: Wrong Dimension | `0100009013566000` | 1.0.4 | No |  |
| Thronebreaker: The Witcher Tales | `0100E910103B4000` | 1.0.2 | No |  |
| Ticket To Ride | `010081D01E246000` | 1.10.0 | No |  |
| Tiebreak: Official Game of the ATP and WTA | `010008301AA96000` | 1.5.0 | No |  |
| Timespinner | `0100DD300CF3A000` | 1.0.2 | No |  |
| Tinykin | `0100A73016576000` | 1.1.1 | No |  |
| Tomb Raider: Definitive Edition | `0100092021C80000` | 1.0.1, 1.0.4 | No |  |
| Tomodachi Life: Living the Dream | `010051F0207B2000` | 1.0.4 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a><br><a href="https://github.com/davdxpx"><img src="https://img.shields.io/badge/davdxpx-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="davdxpx"></a> |
| Tony Hawk's™ Pro Skater™ 3 + 4 | `01000AD01F94A000` | 1.07 | No |  |
| Tony Hawk’s™ Pro Skater™ 1 + 2 | `0100CC00102B4000` | 1.0.3 | No |  |
| Tools Up! Ultimate Edition | `010075001CDAA000` | 1.0.1 | No |  |
| Touhou Danmaku Kagura Phantasia Lost | `010082301EC24000` | 1.18.1 | No |  |
| Touhou Koumakyou: New Classic - the Embodiment of Scarlet Devil | `01007680281C2000` | 1.08 | No |  |
| Touhou Mystia's Izakaya | `01000BA01D500000` | 1.0.2 | No |  |
| TowerFall | `0100A1C00359C000` | 1.4.1.6 | No |  |
| Toy Story 3 Complete Edition | `01001DC025BC4000` | 1.0.3 | No |  |
| Trails in the Sky 1st Chapter | `01002C9022770000` | 1.0.7, 1.0.8 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Trails in the Sky 1st Chapter (Asia) | `01001E9023920000` | 1.0.6.1 | No |  |
| Trails in the Sky 2nd Chapter | `01007A2027548000` | 1.0.3, 1.0.5 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Trails in the Sky 2nd Chapter (Asia) | `0100E8B028B54000` | 1.0.3a | No |  |
| Transistor | `0100BE500BEA2000` | 1.0.2 | No |  |
| Travis Strikes Again: No More Heroes | `010011600C946000` | 1.2.1 | No |  |
| TRIALS of MANA (Korean version) | `0100E2D00FE90000` | 1.1.1 | No |  |
| TRIANGLE STRATEGY | `0100CC80140F8000` | 1.1.1 | No | <a href="https://github.com/zelkibuilds"><img src="https://img.shields.io/badge/zelkibuilds-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="zelkibuilds"></a> |
| Troublemaker | `01001040220E8000` | 1.0.2 | No |  |
| TSUKIHIME A piece of blue glass moon | `010057A01E4D4000` | 1.0.2 | No |  |
| TUNIC | `0100DA801624E000` | 1.0.3 | No | <a href="https://github.com/rossmessing"><img src="https://img.shields.io/badge/rossmessing-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="rossmessing"></a> |
| Turbo Overkill | `0100D1A01D7BA000` | 1.2.0 | No |  |
| Turok | `010085500D5F6000` | 3.2.0 | No |  |
| Turok 2: Seeds of Evil | `0100CDC00D8D6000` | 3.0.2 | No |  |
| Twelve Minutes | `0100CD701434C000` | 1.0.1 | No |  |
| Two Point Campus | `0100D4A012FF2000` | 10.2.144623 | No |  |
| Two Point Hospital | `010031200E044000` | 1.0.14 | No |  |
| Ultimate Chicken Horse | `0100FCF002A58000` | 1.13.13.765 | No |  |
| Ultra Kaiju Monster Rancher | `01008E0019388000` | 1.0.1 | No |  |
| ULTRA STREET FIGHTER II: The Final Challengers | `01007330027EE000` | 1.1.1 | No |  |
| Umineko When They Cry Saku: Symphony of Catbox and Dreams | `01006A300BA2C000` | 1.0.3 | No |  |
| Unavowed | `0100C18014DC0000` | 1.1.0 | No |  |
| Uncharted Waters IV with Power-Up Kit HD Version | `0100F0E0136BE000` | 1.0.2 | No |  |
| UNDER NIGHT IN-BIRTH Exe:Late[cl-r] | `010038C00EC34000` | 1.0.3 | No |  |
| UNDER NIGHT IN-BIRTH II Sys:Celes | `0100BD401D18A000` | 1.42 | No |  |
| Undertale | `010080B00AD66000` | 1.11 | No |  |
| Unicorn Overlord | `010069401ADB8000` | 1.05 | Yes |  |
| Unicorn Overlord (Asia) | `010054B01AD92000` | 1.05 | No |  |
| UnMetal | `01008F4014A74000` | 1.2.0 | No |  |
| Unpacking | `0100701015846000` | 2.01 | No |  |
| Unravel Two | `0100E5D00CC0C000` | 1.0.1 | No |  |
| Until Then | `010019C023004000` | 1.0.7, 1.0.9 | No |  |
| Until Then (Japanese release) | `0100FA30239FA000` | v393216, v458752 | No |  |
| Untitled Goose Game | `010082400BCC6000` | 458752 | No | <a href="https://github.com/Alliance-Sky"><img src="https://img.shields.io/badge/Alliance--Sky-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Alliance-Sky"></a> |
| Urban Jungle | `0100304027592000` | 1.0.1 | No |  |
| Urban Myth Dissolution Center | `0100B2401D2A8000` | 1.3.0 | No |  |
| Vagante | `01005010150CA000` | 1.0.2, 1.1.1 | No |  |
| Valiant Hearts: Coming Home | `0100EDB01D368000` | 1.0.1 | No |  |
| Valiant Hearts: The Great War (standalone) | `010099700B01A000` | 1.0 | No |  |
| Valkyria Chronicles 4 | `01005C600AC68000` | 1.0.0 | No |  |
| Valkyria Chronicles 4 | `0100C11009378000` | 1.0.1 | No |  |
| Vampire Crawlers | `010040502453E000` | v1.5.1 | No |  |
| Vampire Survivors | `010089A0197E4000` | 1.14.111 | No |  |
| Vampyr | `01000BD00CE64000` | 0.4 | No |  |
| Velocity 2X | `010002800B818000` | 1.0.10 | No |  |
| Viewfinder | `0100F9D023176000` | 1.0.0 | No | <a href="https://github.com/dnyan007"><img src="https://img.shields.io/badge/dnyan007-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="dnyan007"></a> |
| Village in the Shade | `0100254027E50000` | 1.0.0, 1.3.1 | No |  |
| Viractal | `0100FD501F95A000` | 1.4.5 | No |  |
| Voice of Cards: The Beasts of Burden | `010022D016030000` | 1.0.1 | No |  |
| Voice of Cards: The Forsaken Maiden | `0100C39012E2A000` | 1.0.3 | No |  |
| Voice of Cards: The Isle Dragon Roars | `010071400F836000` | 1.0.3 | No |  |
| Volcano Princess | `01007CB025C58000` | 1.0.2 | No |  |
| Voxelgram | `0100082010A4E000` | 2.1.11 | No |  |
| Warhammer 40,000: Mechanicus | `0100C6000EEA8000` | 1.4.4 | No |  |
| Warhammer Survivors | `0100CAA026246000` | 1.0.0 | No |  |
| WarioWare: Get It Together! | `0100563010E0C000` | 1.0.0 | No | <a href="https://github.com/intermission88"><img src="https://img.shields.io/badge/intermission88-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="intermission88"></a> |
| WarioWare: Move It! | `010045B018EC2000` | 1.0.0 | No |  |
| WARRIORS OROCHI 4 Ultimate | `010016A00AEC0000` | 1.0.13 | No |  |
| We Love Katamari REROLL + Royal Reverie | `010089D018D18000` | 1.0.2, 1.0.3 | No | <a href="https://github.com/Filip722"><img src="https://img.shields.io/badge/Filip722-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="Filip722"></a> |
| Webbed | `0100842014E72000` | 1.0.0 | No |  |
| Well Dweller | `0100217023F6C000` | 1.0.0 | No |  |
| What Remains of Edith Finch | `010038900DFE0000` | 1.0.0 | No |  |
| Whisper of the House | `010003B027152000` | 1.2.0.9 | No |  |
| Wife Quest | `010082D014B98000` | 1.0.2 | No |  |
| Windswept | `0100B3202490A000` | 1.0.2 | No |  |
| Wingspan | `0100E05011350000` | 1.7.723 | No |  |
| Winning Post 10 2026 | `01000AE025452000` | 1.0.4 | No |  |
| WITCH ON THE HOLY NIGHT | `010012A017F18000` | 1.0.3 | No |  |
| WITCH ON THE HOLY NIGHT | `0100751018DBA000` | 1.0.3 | No |  |
| Wolfenstein II: The New Colossus | `01009040091E0000` | 1.2 | No |  |
| Wolfenstein: Youngblood | `01003BD00CAAE000` | 1.6 | No |  |
| Wolfenstein: Youngblood (Japanese release) | `0100D1F00EB72000` | 1.6 | No |  |
| Woodo | `01001B90277BE000` | 1.1 | No |  |
| World War Z | `010099F013898000` | 1.0.8 | No |  |
| Wreckfest | `0100DC0012E48000` | 1.0.2 | No |  |
| Wreckfest (Japanese release) | `0100908017CC8000` | 1.0.2 | No |  |
| WWE 2K18 | `010009800203E000` | 1.04 | No |  |
| XCOM 2 Collection | `0100D0B00FB74000` | 1.0.3 | No |  |
| Xenoblade Chronicles 2 | `0100E95004038000` | 2.1.0, 3.0.1 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Xenoblade Chronicles 2 (Japan) | `0100F3400332C000` | 3.0.1 | No |  |
| Xenoblade Chronicles 2: Torna - The Golden Country | `0100C9F009F7A000` | 2.0.1 | No |  |
| Xenoblade Chronicles 3 | `010074F013262000` | 2.2.1 | Yes | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Xenoblade Chronicles X: Definitive Edition | `0100453019AA8000` | 1.0.2 | Yes |  |
| Xenoblade Chronicles: Definitive Edition | `0100FF500E34A000` | 1.1.2 | No | <a href="https://github.com/tapionallanaire"><img src="https://img.shields.io/badge/tapionallanaire-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="tapionallanaire"></a> |
| Xuan Yuan Sword 7 | `010029F01BA3E000` | 1.0.0 | No |  |
| Yakuza Kiwami | `0100C9801FEE6000` | 1.01 | No |  |
| Yasha Legends of the Demon Blade | `010009C01DDDA000` | 1.0.0 | No |  |
| Yo-kai Gakuen Y: Waiwai Gakuen Seikatsu | `010051D010FC2000` | 4.0.0 | No |  |
| Yo-kai Watch 4++ | `010086C00AF7C000` | 2.2.0 | No |  |
| Yoru, Tomosu | `0100C2901153C000` | Base game (v0) | Yes |  |
| Yoshi and the Mysterious Book | `0400245021D2C000` | 1.0.2 | No |  |
| Yoshi's Crafted World | `01006000040C2000` | 1.0.1 | No | <a href="https://github.com/999sian"><img src="https://img.shields.io/badge/999sian-181717?style=flat-square&logo=github&logoColor=white" style="vertical-align: middle;" alt="999sian"></a> |
| Ys IX: Monstrum Nox | `0100E390124D8000` | 1.0.3 | No |  |
| Ys Memoire: Revelations in Celceta | `01006E0022D04000` | 1.0.0 | No |  |
| Ys Memoire: The Oath in Felghana | `0100F4001E3A0000` | 1.0.1 | No |  |
| Ys VIII: Lacrimosa of DANA | `01007F200B0C0000` | 1.0.5 | No |  |
| Ys X: Nordics | `0100BAC01E57E000` | 1.0.3 | No |  |
| Yu-Gi-Oh! Legacy of the Duelist : Link Evolution | `010022400BE5A000` | 1.0.1 | No |  |
| ZENONIA 1 | `01006BE029808000` | 1.1.1 | No |  |
| Zombie Army 4: Dead War | `01000BF0152FA000` | 1.0.0, 1.1.0 | No |  |
| Zumba - Galactic Marble Blast | `0100E62024012000` | 1.0 | No |  |

<!-- PEANUTS end: the Supported games table -->

0.2.2.1 was checked on an AYN Thor (Adreno 740): a build from scratch of DAVE THE DIVER, the game 0.2.2 stopped at "Making shaders for this phone", made its shaders and finished. 0.2.2 was checked there before: the update from 0.2.1 kept every build kit and the games' history, and Super Mario Odyssey and Mario Kart 8 Deluxe were played at 60 fps along their whole test route.

## Features <!-- PEANUTS -->

What Peanuts Native has beyond running a game, and who made it. Everyone's work is under [Credits](#credits-and-license). <!-- PEANUTS: the features table -->

<details> <!-- PEANUTS: folded -->
<summary><b>All features and who made them</b></summary>

<!-- PEANUTS begin: the features, written by peanuts/scripts/credits.py from peanuts/contributors.tsv. Edit that file, not this part -->

| Feature | What it is | Made by | Pull requests |
|---|---|---|---|
| .pchtxt patches | Applied as they are, no PC and no IPS, and Ryujinx zips install as they are packed. | [davdxpx](https://github.com/davdxpx) | #1092 |
| A mod's own shaders | Models and effects a mod brings draw completely, its shaders are translated once. | [davdxpx](https://github.com/davdxpx) | #1147 |
| amiibo | A stand of the host's own with no keys, the amiibo area of a game's page with import, and the card, tab and show while a game looks for one. | [davdxpx](https://github.com/davdxpx) | #711 to #713, #1329 |
| App updates | A page with the whole notes, a download that goes on where it stopped, every failure in words, and a Changelog in Settings. Hotfix versions and a Beta channel: the update page marks a beta, and the switch works at once. | [davdxpx](https://github.com/davdxpx) | #1344, #1345, #1481, #1502 |
| Build from the game page | Base, update and DLC as cards, the Builds page that follows every build, a percent that follows the time, Only while charging and Overnight. | [davdxpx](https://github.com/davdxpx) | #1037, #1039, #1131 |
| Build kit versions | Every game's build kit says what each of its versions brought and who made it. | [davdxpx](https://github.com/davdxpx) | #1347 |
| Build kits | Each game's tables as a signed kit with no code in it, fetched only once the player allows it, for an app of 35 MB instead of 86. From 0.2.0 each app line reads its own kits release, each kit names the oldest app that reads it, and an unsigned kit brings no code. | [davdxpx](https://github.com/davdxpx) | #1104, #1140, #1228, #1261, #1845, #2097, #2063 |
| Build queue | Games build one after the other while you are away, wait for heat, battery and play, and a game that crashes, hangs or fills the storage never holds the next one. | [davdxpx](https://github.com/davdxpx) | #448, #555, #813 |
| Building from .nsz and .xcz | Compressed files in the app and in the desktop builder, rebuilt below the reader. | [davdxpx](https://github.com/davdxpx) | #186 |
| Cheats after a game update | A cheat file keeps working on a newer version of the game: each place is found again by the code around it and checked before a cheat writes there. | [davdxpx](https://github.com/davdxpx) | #677 |
| Cheats for every game | Code cheats on Android, live status and reload, import of zip, txt and folders in every common layout, the Mods & Cheats page, the in-game tab and number fields. | [davdxpx](https://github.com/davdxpx) | #436 to #441 |
| Code mods with hooks | exlaunch modules start, their hooks work and the Mods card says so (Pokémon Compass), and Cobalt for Fire Emblem Engage gets an SD card and its plugins. | [davdxpx](https://github.com/davdxpx) | #1101, #1133, #1497 |
| Companion versions | A page for each version with its notes as text, and a companion screen without system bars or a frozen Back. | [davdxpx](https://github.com/davdxpx) | #104, #191 |
| Companions on every device | From the in-game menu, beside the game with a controller, on a TV, and Settings, Screens that fits the device. | [davdxpx](https://github.com/davdxpx) | #1134, #1146, #1200 |
| Controllers | Each controller drawn as it really looks and live, every controller in one place with Test every button, and a Players window: the handheld is player 1, and a friend joins with L and R. | [davdxpx](https://github.com/davdxpx) | #2015, #2043, #2044 |
| Crash-safe saves | A save is written in place with a recovery journal, and only changed files are copied. | [vhoxha08](https://github.com/vhoxha08) | #732, #733 |
| CTGP Deluxe in Mario Kart 8 Deluxe | Converts the original download on the device: all 64 tracks, 16 extra cups beside the game's own, title screen, speedometer, second music, song titles, records and trophies of their own. Add again and a picked atmosphere folder never make a second copy. | [davdxpx](https://github.com/davdxpx) | #1135, #1256, #1489, #1493 |
| DLC mods and the order of mods | A mod for a DLC changes that DLC, and you choose which mod wins. | [davdxpx](https://github.com/davdxpx) | #1091, #1253 |
| EGL and OpenGL ES | Forwarded on Android and shared with NVN, for STORM CONNECTIONS. | [tapionallanaire](https://github.com/tapionallanaire) | #843, #844, #847, #850, #853 |
| Faster shader split and rewrite | Yaz0 in C (Mario Kart 8 Deluxe's split from 8:09 to 16 s on the phone), the walk of a .nup by its nodes, and the code rewrite on the fast cores. | [davdxpx](https://github.com/davdxpx) | #150 |
| First-run setup | One question at a time, and the peanut cracks open as you go. After an update Set up works and built games stay, and a phone whose folder picker shows nothing has a way past. | [davdxpx](https://github.com/davdxpx) | #698, #1464, #1504 |
| From the big app to the small one | Built games keep playing without a kit and without internet, and the first build asks in plain words. | [davdxpx](https://github.com/davdxpx) | #1346 |
| Frontends | The Frontend folder for Cocoon and others, and covers and banners from ES-DE and Cocoon. | [davdxpx](https://github.com/davdxpx) | #681, #1137 |
| Game page | The game at the left and its areas at the right, the same on phones, explained on the second screen, opened with a quick Y, with the shader update as one quiet line. | [davdxpx](https://github.com/davdxpx) | #445 to #447, #704, #840 |
| Get mods | The mods tried in Peanuts Native, from their makers' own sites, in a game's Mods tab. | [davdxpx](https://github.com/davdxpx) | #2099 |
| GPU driver page | Picking and adding a driver, and Mali phones pointed to a PanVK build that can run games. | [davdxpx](https://github.com/davdxpx) | #106, #296 |
| Guest Vulkan | The presentation path for games that bring their own Vulkan renderer. | [tapionallanaire](https://github.com/tapionallanaire) | #996 |
| Home | Five views, the phone dock, filter tabs only where there are games, Continue and New, the jump by letter, the tablet split, the pad's own buttons, and long libraries that stay quick. | [davdxpx](https://github.com/davdxpx) | #897, #1115 |
| Import pack | A pack made on a computer or another phone, before the first build. | [davdxpx](https://github.com/davdxpx) | #260, #404 |
| In-game menus | The game menu for the session, the quick menu with its tabs, two menus, one menu or the bottom screen, and a quick menu button of your own. | [davdxpx](https://github.com/davdxpx) | #678 to #680 |
| Incremental builds | Each stage of a phone build keeps what an earlier build made, by its exact inputs, checks a sample byte for byte and makes again only what changed, with a full check later while the phone charges. An Import again of Animal Crossing: New Horizons went from 7 min 31 s to 1 min 2 s on an AYN Thor. | [davdxpx](https://github.com/davdxpx) | #150 |
| Issue forms and the game catalog | Seven forms and the Supported games table from one source, kept up to date by themselves. | [davdxpx](https://github.com/davdxpx) | #175 |
| Load NSP and XCI directly | Uncompressed files build and play in place, without a second copy. | [tapionallanaire](https://github.com/tapionallanaire) | #1183 |
| Menu sounds | A soft tone for each step, choice and Play, with one switch shared with the in-game menus. | [davdxpx](https://github.com/davdxpx) | #1019 |
| Mod kits | A ported mod's conversion as a signed kit with versions, What's new, Update and Go back, CTGP Deluxe first. | [davdxpx](https://github.com/davdxpx) | #1343 |
| On-screen controller | Every button, stick and the D-pad on its own: drag it, size it from 0.5x to 4x, hide it or reset it, with touches that feel right between buttons and on the D-pad. A settings page with a live preview, a layout for each game, colours and a flat, bold look, sticks that sit under your thumb or turn the camera with a swipe, controls that hide while a controller is in use, Home, Capture and buttons that press several at once, a game's own settings, and layouts shared as .pnc files or brought over from RetroArch. | [davdxpx](https://github.com/davdxpx) | #2302, #2303, #2309, #2419 to #2423, #2426, #2427 |
| Online play in the host | Mario Kart 8 Deluxe signs in, matches and finishes races on Nextendo Network, Animal Crossing: New Horizons signs in and hosts, each host's certificate pinned, and network waits that never hold the game's core. The Nextendo provider is switched off for now, since Nextendo has shut down its servers, and its code stays. | [elliott-groves](https://github.com/elliott-groves) | #2267 |
| Peanuts Local | Local wireless play on the same Wi-Fi: the co-op module, the host's side, player IDs, rooms to host and join, the Players tab with Remove, and the guide. Big packets go over the room's own link, and every player runs on the host's clock, so phones with different screens stay in step. Just press Play, then make or join a room in the game, for every game Home shows. | [davdxpx](https://github.com/davdxpx) | #1221 to #1226, #1483, #1505, #1663, #2173 |
| Peanuts Online | Online play on Nextendo Network with each user's own account. The game page and the quick menu's Online card say whether and as whom a game plays online, and your Nextendo friends, play history and what friends see are in the app. Mario Kart 8 Deluxe is the first game. The Nextendo provider is switched off for now, since Nextendo has shut down its servers, and its code stays. | [davdxpx](https://github.com/davdxpx) | #2267, #2269 to #2276 |
| Play beside other apps' sound | Music or a video goes on while a game runs. | [beep124214eaw](https://github.com/beep124214eaw) | #819 |
| Pop-ups | Short messages that slide in over the game and go on their own, with a second line, ones that stay until you act, and the app's look. Every dialog has the same clean spacing and edges. | [davdxpx](https://github.com/davdxpx) | #1139, #1868, #2432, #2433 |
| Save cheats as a ZIP | The cheats you added leave the app again, byte for byte, in the folders a Switch with Atmosphère reads. | [davdxpx](https://github.com/davdxpx) | #1330 |
| Saves folder | One folder for every game's save, which sync apps and save editors can reach. | [aaron4567891-prog](https://github.com/aaron4567891-prog) | #1770 |
| Saves for each user | The Saves tab and Settings work on the save of the user you pick, and a save can be copied to another user. | [davdxpx](https://github.com/davdxpx) | #432, #442 |
| Settings | Ten sections, one search, the bottom screen that explains each row, About with Peanuts cracked, and an icon of its own for every row and folder. On a phone every section is on one screen with what it is set to. | [davdxpx](https://github.com/davdxpx) | #312, #315, #405, #827, #1118, #2359 |
| Several game folders | Games, updates and DLC from the phone and the SD card in one library. | [davdxpx](https://github.com/davdxpx) | #696, #1024 |
| Shader updates | After an app update, a game with a shader delta prepares only the shaders that changed: Tomodachi Life kept 14,271 of its 14,469 on an AYN Thor. | [davdxpx](https://github.com/davdxpx) | #1812, #2072 |
| Share build log | One zip with everything a build left. | [davdxpx](https://github.com/davdxpx) | #139 |
| Smooth Experience | Games start with their cover instead of logs and notices, and tester messages only in Developer view. | [davdxpx](https://github.com/davdxpx) | #852 |
| Sort on Home | By last played, name, recently added and play time. | [intermission88](https://github.com/intermission88) | #557 |
| Stats on the bottom screen | Play time, the stats page, its console mode and frame rate cap, its new look, frame generation's pill and a pause button. It follows the app's theme. | [intermission88](https://github.com/intermission88) | #282, #289, #523, #955 to #957, #1410, #1789, #1853, #2457 |
| Swap screens | The game on the other display and the companion on the built-in one, also after Recents. | [davdxpx](https://github.com/davdxpx) | #136 |
| The builder for PC, Mac and Linux | With packs on every thread on Windows, and Oodle and Unreal shaders on macOS and Apple Silicon. | [intermission88](https://github.com/intermission88) | #13, #70, #72, #328, #481, #889 |
| The cover lifts into the game | It grows out of Home into the start screen. | [davdxpx](https://github.com/davdxpx) | #1099 |
| The CRT filter | Scanlines, CRT and Curved CRT, live from the in-game menu. | [danielcamilo1](https://github.com/danielcamilo1) | #397 |
| The launcher on the second screen | The focused game, its build or the logo on the bottom screen, with motion, a start page and the pad's buttons. | [davdxpx](https://github.com/davdxpx) | #94 |
| The overlay | A live frame-time graph, 1% low and chip temperature. | [intermission88](https://github.com/intermission88) |  |
| The overlay's pill | And an overlay that hides while the stats page shows, the in-game menu's look, its settings on one row each, and the table in the same look. | [intermission88](https://github.com/intermission88) | #516, #538, #1201, #1419, #1658 |
| Themes and pictures | Ten themes beside Classic over both screens, and a cover and banner of your own for every game. Themes can redesign almost every part of the app, with a Glass switch and the Lens look, and the bottom screen's start frame and stats follow the theme. | [davdxpx](https://github.com/davdxpx) | #1095, #1107, #1938, #2324, #2457 |
| TV and monitors | A TV is never taken for the second screen, Play on the TV is a choice, and the AYN Odin 2's hidden screen is not used. | [davdxpx](https://github.com/davdxpx) | #407, #1217, #1342 |
| Update found | A newer update or DLC beside a built game says so on its cover, and one tap builds it in. | [davdxpx](https://github.com/davdxpx) | #150 |
| Users and Miis | Users with pictures, Miis drawn from your own firmware, an editor, import from other emulators, and the question Who's playing? at the start. Built for one screen and a controller, and a Mii editor with no dead ends. | [davdxpx](https://github.com/davdxpx) | #321, #400, #1809, #1903 |
| Xenoblade Chronicles | Definitive Edition, 2 and 3 on Android. Xenoblade Chronicles 2 and Definitive Edition at 60 fps. | [tapionallanaire](https://github.com/tapionallanaire) | #639 to #642, #645, #1538, #1539 |

<!-- PEANUTS end: the features -->

</details> <!-- PEANUTS: folded -->

## What you need

- An Android phone or handheld. A dual-screen Android handheld is recommended: the companion runs on its second
  screen. Peanuts Native is developed and tested on the AYN Thor. On a single-screen phone the game runs too, without
  the companion.
- Android 13 or later, a Snapdragon GPU with Vulkan 1.3, and 12 GB of RAM recommended (less is fine
  when the game runs fine on your phone). A Turnip Vulkan driver is
  recommended; the app can download one.
- Free storage for the game and its build. Plan for the size of the game plus a few GB.
- Your own `prod.keys`, your own firmware dump (a folder or a `.zip`) and your own game dump (NSP, XCI, either compressed
  as NSZ or XCZ, or a dump folder), with its update.

## Your keys and games

Peanuts Native only runs games you dumped from your own console, with keys from that console. It contains no Nintendo
code, firmware or keys, never downloads any, and does not link to places that offer them. Nobody from this project
will ever ask you for money, keys or game files.

## Getting started

1. Install the APK and allow All files access when asked.
2. On the first screen, add your **Keys** (`prod.keys`), pick your **Game folder**, and add your **Firmware**. Both
   keys and firmware are needed before the first build. A build folder is optional (Settings, Library, **Build
   folder**): pick one, on the phone or the microSD card, to keep every build there, organized by title ID.
3. Open a game from the library and tap **Build**. The app imports the game, rewrites its code, translates its
   shaders and installs its companion. Most games take 5 to 40 minutes on the Thor.
4. Tap the game to play. The companion starts on the bottom screen.

Hold a game's cover to open its own page: picture and speed settings, mods, the companion, saves and storage.
After an app update, rebuilding every game is strongly recommended: hold the cover, open **Storage**, tap
**Build again**, then **Rebuild**.

## Settings worth knowing

- **Console mode**: Docked or Handheld, for all games in Settings and per game on its page. It can also be changed
  while the game runs, from the in-game panel.
- **Resolution scale** (first version): 0.5x to 2x of the size the game draws at. Not every effect follows it.
- **Mods & Cheats**: hold the cover, then **Mods & Cheats**. Add cheats or mods from a file, zip or folder; each one
  has its own switch, also in the in-game panel's **Mods** tab. A mod that changes the game's code gets its own build,
  and **Play** waits for it, so a modded save never opens without its mod.
- **Saves**: back up, restore, import and **Delete save data** on the game's **Saves** tab.

A game can also be built on a computer and pushed to the device: see [BUILDER.md](../development/BUILDER.md). The builder is tested
on macOS and Linux.

## Companions

Open Settings, then Screens, then Dual-screen companions, to see every companion and every release of it. You can install, update, remove or
roll back to an earlier release, and each download is checked against its published checksum before it is used. A
game without a companion shows its live stats on the bottom screen, or its cover, or leaves the screen to Android
(Settings, Screens, **Games without a companion**). Companion screens give haptic feedback when you
tap them.

The companions themselves are published in
[eden-duo-companions](https://github.com/igawa6/eden-duo-companions), with screenshots and what each one shows.

## FAQ

**Is this piracy?** No. It runs only a dump of a game you own, made from your own console, and ships no game code,
firmware or keys.

**My game update is different from the table. Will it work?** The game's page tells you. Some games support more than
one update; others need the exact one listed. For an unsupported update the app asks before building, and the result
may not start.

**Can I share my built game or its shaders?** No. Both are made from your own game's files. Share nothing derived
from a game, and point other players to their own dump instead.

**Does the companion slow the game down?** Very little. The games above hold their frame rate with the companion
running.

More questions and troubleshooting: [Questions and answers](../players/faq/README.md).

## Contributing

See [CONTRIBUTING.md](../../CONTRIBUTING.md) for adding a game, fixing a bug and testing on a device. Run
`sh peanuts/scripts/install-hooks.sh` once after cloning.

## Credits and license

Peanuts Native is based on [Banana Native](https://git.eden-emu.dev/moceure/BananaNative) by moceure, built on
[nxnative](https://github.com/seedds/nxnative) by seedds (MIT). The companion runtime and package format come from
[Eden Duo](https://github.com/igawa6/eden-duo).

Some fixes are adapted from [nx2android](https://github.com/shirai91/nx2android) (MIT). Cheat files use the `.mncf` format
library of [Mistel](https://github.com/davdxpx/mistel) by davdxpx and the Mistel contributors (MIT). Miis are drawn with
[vee](https://github.com/j0lol/vee) and [bcdec](https://github.com/iOrange/bcdec) (both MIT). Animal Crossing: New
Horizons' 60 fps choice uses [ACNH 60 FPS + SpeedFix](https://github.com/tmouh/acnh-60fps) v1.4.5 by tmouh
(CC BY-NC 4.0). Frame generation is ported from Eden and lsfg-vk.

### Contributors <!-- PEANUTS -->

Everyone who brought code, games and tools to Peanuts Native, with what they made. The pull requests are named for the larger contributions. Thank you all. <!-- PEANUTS: the credits by person -->

<!-- PEANUTS begin: the contributors, written by peanuts/scripts/credits.py from peanuts/contributors.tsv. Edit that file, not this part -->

#### [@intermission88](https://github.com/intermission88) | Core team & community manager

- **Brought to Peanuts Native:** 13 Sentinels: Aegis Rim, Advance Wars 1+2: Re-Boot Camp, AO Tennis 2, Captain Toad: Treasure Tracker, Digimon Story Time Stranger, EA Sports FC 27, Kirby and the Forgotten Land, Kirby Star Allies, Kirby's Return to Dream Land Deluxe, LEGO 2K Drive, LEGO CITY UNDERCOVER, LEGO MARVEL Super Heroes, Mario Kart 8 Deluxe, Minecraft Dungeons II, STORY OF SEASONS: Grand Bazaar, Super Mario 3D World + Bowser's Fury, Super Mario RPG, Tetris Effect: Connected, Tomodachi Life: Living the Dream, WarioWare: Get It Together!
- **The builder for PC, Mac and Linux:** With packs on every thread on Windows, and Oodle and Unreal shaders on macOS and Apple Silicon. (#13, #70, #72, #328, #481, #889)
- **Stats on the bottom screen:** Play time, the stats page, its console mode and frame rate cap, its new look, frame generation's pill and a pause button. It follows the app's theme. (#282, #289, #523, #955 to #957, #1410, #1789, #1853, #2457)
- **The overlay's pill:** And an overlay that hides while the stats page shows, the in-game menu's look, its settings on one row each, and the table in the same look. (#516, #538, #1201, #1419, #1658)
- **Sort on Home:** By last played, name, recently added and play time. (#557)
- **Graphics:** The CRT filter's Dot matrix and LCD3x looks, and the filter on the bottom screen's companion too. (#1543, #1548)
- **Project:** The guide for adding a game (`peanuts-docs/development/NEW-GAME.md`). (#34)
- **Graphics:** Multisample resolves into a smaller texture, Resolution scale for integer targets, images viewed in the format the shader declares, and movie colours by the stream. (#629, #734, #962, #1094)
- **Speed:** Kirby and the Forgotten Land's frame limits on its own clock, caps for games that pace by whole refreshes, and a lock that can spin before it sleeps. (#624, #963, #992)
- **Games:** LEGO MARVEL Super Heroes' streets, EA SPORTS FC 27's second controller, names in STORY OF SEASONS: Grand Bazaar, small Unreal heap blocks, and the release notes popup on Android 13. (#35, #551, #729)
- **Tools:** The on-device packer keeps ptcl shaders, the Unreal shader step on exFAT drives, the NVN sampler builder's getters, and a title's icon beside its .nup. (#37, #38, #71, #268)
- **The overlay:** A live frame-time graph, 1% low and chip temperature.
- **Games:** Kirby's frame stalls through texture placement, Mario Kart 8 Deluxe packs with update 4.0.1, Tomodachi Life on the AYN Thor, Digimon Story Time Stranger's errors and Tetris Effect's launch crash. (#40, #86, #114)
- **Games:** EA SPORTS FC 27's black pictures and its update at 60 fps, Frostbite games no longer held at 30 Hz, Minecraft Dungeons II's GPU hang at the boat, and AO Tennis 2's white crowd. (#2402, #2447, #2448, #2451, #2466)
- **Graphics:** Kirby and the Forgotten Land's trees and star door frames: a vertex input no attribute feeds reads (0, 0, 0, 1). (#1702)

#### [@davdxpx](https://github.com/davdxpx) | Co-maintainer & release manager

- **Brought to Peanuts Native:** Tomodachi Life: Living the Dream
- **Peanuts Local:** Local wireless play on the same Wi-Fi: the co-op module, the host's side, player IDs, rooms to host and join, the Players tab with Remove, and the guide. Big packets go over the room's own link, and every player runs on the host's clock, so phones with different screens stay in step. Just press Play, then make or join a room in the game, for every game Home shows. (#1221 to #1226, #1483, #1505, #1663, #2173)
- **Peanuts Online:** Online play on Nextendo Network with each user's own account. The game page and the quick menu's Online card say whether and as whom a game plays online, and your Nextendo friends, play history and what friends see are in the app. Mario Kart 8 Deluxe is the first game. The Nextendo provider is switched off for now, since Nextendo has shut down its servers, and its code stays. (#2267, #2269 to #2276)
- **Controllers:** Each controller drawn as it really looks and live, every controller in one place with Test every button, and a Players window: the handheld is player 1, and a friend joins with L and R. (#2015, #2043, #2044)
- **CTGP Deluxe in Mario Kart 8 Deluxe:** Converts the original download on the device: all 64 tracks, 16 extra cups beside the game's own, title screen, speedometer, second music, song titles, records and trophies of their own. Add again and a picked atmosphere folder never make a second copy. (#1135, #1256, #1489, #1493)
- **amiibo:** A stand of the host's own with no keys, the amiibo area of a game's page with import, and the card, tab and show while a game looks for one. (#711 to #713, #1329)
- **Home:** Five views, the phone dock, filter tabs only where there are games, Continue and New, the jump by letter, the tablet split, the pad's own buttons, and long libraries that stay quick. (#897, #1115)
- **Themes and pictures:** Ten themes beside Classic over both screens, and a cover and banner of your own for every game. Themes can redesign almost every part of the app, with a Glass switch and the Lens look, and the bottom screen's start frame and stats follow the theme. (#1095, #1107, #1938, #2324, #2457)
- **Incremental builds:** Each stage of a phone build keeps what an earlier build made, by its exact inputs, checks a sample byte for byte and makes again only what changed, with a full check later while the phone charges. An Import again of Animal Crossing: New Horizons went from 7 min 31 s to 1 min 2 s on an AYN Thor. (#150)
- **Faster shader split and rewrite:** Yaz0 in C (Mario Kart 8 Deluxe's split from 8:09 to 16 s on the phone), the walk of a .nup by its nodes, and the code rewrite on the fast cores. (#150)
- **Build queue:** Games build one after the other while you are away, wait for heat, battery and play, and a game that crashes, hangs or fills the storage never holds the next one. (#448, #555, #813)
- **Build from the game page:** Base, update and DLC as cards, the Builds page that follows every build, a percent that follows the time, Only while charging and Overnight. (#1037, #1039, #1131)
- **Update found:** A newer update or DLC beside a built game says so on its cover, and one tap builds it in. (#150)
- **Build kits:** Each game's tables as a signed kit with no code in it, fetched only once the player allows it, for an app of 35 MB instead of 86. From 0.2.0 each app line reads its own kits release, each kit names the oldest app that reads it, and an unsigned kit brings no code. (#1104, #1140, #1228, #1261, #1845, #2097, #2063)
- **Shader updates:** After an app update, a game with a shader delta prepares only the shaders that changed: Tomodachi Life kept 14,271 of its 14,469 on an AYN Thor. (#1812, #2072)
- **Build kit versions:** Every game's build kit says what each of its versions brought and who made it. (#1347)
- **From the big app to the small one:** Built games keep playing without a kit and without internet, and the first build asks in plain words. (#1346)
- **Building from .nsz and .xcz:** Compressed files in the app and in the desktop builder, rebuilt below the reader. (#186)
- **Share build log:** One zip with everything a build left. (#139)
- **Import pack:** A pack made on a computer or another phone, before the first build. (#260, #404)
- **Builds:** One packer job at a time, XCI files read from their secure partition (Hyrule Warriors: Age of Calamity), damaged files named at the import, one progress bar for every build, about 10 MB less app, and the pack's pairs made on the phone. (#151, #404, #764, #1089)
- **Builds:** The 0.1.11 hotfix: Hogwarts Legacy and other big games find their shaders without running out of memory, Xenoblade Chronicles: Definitive Edition and Hades build on the phone again, DLC of a newer key generation imports, a stopped build offers the kit download and says where and why it stopped, and a game's page no longer stalls. Sparking! ZERO's code rewrite runs first and alone again, a stopped build stays stopped after a restart, Pause and Build all say what they do, and the build kit download shows how far it is, with Hide and Cancel. (#1474, #1475, #1477, #1478, #1484, #1506, #1508, #1510, #1514, #1518, #1523, #1528, #1529)
- **Storage:** Clear storage says what goes first and shows that it counts, Free up space says that it deletes, and backups leave out the keys. (#1485, #1520, #1530)
- **Builds:** A build that fails says why, with an ID of its own and Retry only where a retry can help; a game that closes is told by where it happened, and crash logs name the game's thread and the code it was in. (#1498, #1500, #1501)
- **App:** Allow file access as one row on Home, and a companion's Remove, its versions list, a mod's switch and an amiibo import that show they are working. (#1522, #1531, #1532)
- **Cheats for every game:** Code cheats on Android, live status and reload, import of zip, txt and folders in every common layout, the Mods & Cheats page, the in-game tab and number fields. (#436 to #441)
- **Cheats after a game update:** A cheat file keeps working on a newer version of the game: each place is found again by the code around it and checked before a cheat writes there. (#677)
- **Save cheats as a ZIP:** The cheats you added leave the app again, byte for byte, in the folders a Switch with Atmosphère reads. (#1330)
- **Mod kits:** A ported mod's conversion as a signed kit with versions, What's new, Update and Go back, CTGP Deluxe first. (#1343)
- **Code mods with hooks:** exlaunch modules start, their hooks work and the Mods card says so (Pokémon Compass), and Cobalt for Fire Emblem Engage gets an SD card and its plugins. (#1101, #1133, #1497)
- **.pchtxt patches:** Applied as they are, no PC and no IPS, and Ryujinx zips install as they are packed. (#1092)
- **A mod's own shaders:** Models and effects a mod brings draw completely, its shaders are translated once. (#1147)
- **DLC mods and the order of mods:** A mod for a DLC changes that DLC, and you choose which mod wins. (#1091, #1253)
- **In-game menus:** The game menu for the session, the quick menu with its tabs, two menus, one menu or the bottom screen, and a quick menu button of your own. (#678 to #680)
- **Smooth Experience:** Games start with their cover instead of logs and notices, and tester messages only in Developer view. (#852)
- **Pop-ups:** Short messages that slide in over the game and go on their own, with a second line, ones that stay until you act, and the app's look. Every dialog has the same clean spacing and edges. (#1139, #1868, #2432, #2433)
- **On-screen controller:** Every button, stick and the D-pad on its own: drag it, size it from 0.5x to 4x, hide it or reset it, with touches that feel right between buttons and on the D-pad. A settings page with a live preview, a layout for each game, colours and a flat, bold look, sticks that sit under your thumb or turn the camera with a swipe, controls that hide while a controller is in use, Home, Capture and buttons that press several at once, a game's own settings, and layouts shared as .pnc files or brought over from RetroArch. (#2302, #2303, #2309, #2419 to #2423, #2426, #2427)
- **The cover lifts into the game:** It grows out of Home into the start screen. (#1099)
- **Game page:** The game at the left and its areas at the right, the same on phones, explained on the second screen, opened with a quick Y, with the shader update as one quiet line. (#445 to #447, #704, #840)
- **Settings:** Ten sections, one search, the bottom screen that explains each row, About with Peanuts cracked, and an icon of its own for every row and folder. On a phone every section is on one screen with what it is set to. (#312, #315, #405, #827, #1118, #2359)
- **Users and Miis:** Users with pictures, Miis drawn from your own firmware, an editor, import from other emulators, and the question Who's playing? at the start. Built for one screen and a controller, and a Mii editor with no dead ends. (#321, #400, #1809, #1903)
- **Saves for each user:** The Saves tab and Settings work on the save of the user you pick, and a save can be copied to another user. (#432, #442)
- **First-run setup:** One question at a time, and the peanut cracks open as you go. After an update Set up works and built games stay, and a phone whose folder picker shows nothing has a way past. (#698, #1464, #1504)
- **Several game folders:** Games, updates and DLC from the phone and the SD card in one library. (#696, #1024)
- **Frontends:** The Frontend folder for Cocoon and others, and covers and banners from ES-DE and Cocoon. (#681, #1137)
- **Menu sounds:** A soft tone for each step, choice and Play, with one switch shared with the in-game menus. (#1019)
- **App updates:** A page with the whole notes, a download that goes on where it stopped, every failure in words, and a Changelog in Settings. Hotfix versions and a Beta channel: the update page marks a beta, and the switch works at once. (#1344, #1345, #1481, #1502)
- **GPU driver page:** Picking and adding a driver, and Mali phones pointed to a PanVK build that can run games. (#106, #296)
- **The launcher on the second screen:** The focused game, its build or the logo on the bottom screen, with motion, a start page and the pad's buttons. (#94)
- **Swap screens:** The game on the other display and the companion on the built-in one, also after Recents. (#136)
- **Companions on every device:** From the in-game menu, beside the game with a controller, on a TV, and Settings, Screens that fits the device. (#1134, #1146, #1200)
- **TV and monitors:** A TV is never taken for the second screen, Play on the TV is a choice, and the AYN Odin 2's hidden screen is not used. (#407, #1217, #1342)
- **Companion versions:** A page for each version with its notes as text, and a companion screen without system bars or a frozen Back. (#104, #191)
- **App:** Covers that outlive their NSP, controller focus on Home's filters, dump folders in every layout, mod folders kept out of the library, builds known by their build, and a wrong keys file that changes nothing. (#101, #105, #171, #249, #404, #862)
- **App:** The Games page in About with search and a page for each game, the quick menu's Peanuts tab, the PC link to the desktop builder, Add mod from the browser, the second screen's brightness, decrypted amiibo dumps with their game data, the SD card and USB folder picker, and pages without the status bar in landscape, and a frame rate cap list that before a game's first run shows only the caps it takes. A game without Display Fill says so. (#1768, #1776, #1777, #2017, #2064, #2098, #2299, #2431, #2424, #2068)
- **Sound:** Sound that follows the game's pace, so games that slow down no longer drop it. (#399)
- **Speed:** The GPU clock floor that reaches 8 Gen 2 and 8 Gen 3, and pipelines and transform feedback captures learned and made before the next start. (#457, #710)
- **Graphics:** Breath of the Wild's blocky glow. (#178)
- **Games:** Tomodachi Life: Living the Dream: its clock through sleep and restarts, and its boot crash. (#336, #345, #365)
- **Issue forms and the game catalog:** Seven forms and the Supported games table from one source, kept up to date by themselves. (#175)
- **Project:** Reviews of pull requests and answers to issues, the publishing checks in CI and for a contributor's clone, the pull request template, tests that never reach the real repository, the list of protected files, the launcher icon, and this list. (#102, #1111 to #1113, #1129, #1262, #1337)
- **Games:** A fix for Hades on Android 15 and later, for Super Smash Bros. Ultimate's Adventure crash, and for the stall of games whose sound renderer has no effects. (#1905, #1917, #2016)
- **Get mods:** The mods tried in Peanuts Native, from their makers' own sites, in a game's Mods tab. (#2099)
- **App:** Frame generation on for one game and off for another, Landscape (fixed) and Reverse landscape (fixed), skins for the on-screen controller with ARMSX2's layouts and skins taken as they are and one .pnc file that keeps everything, a floating stick that starts under the thumb, a cross D-pad and each button's own opacity and color, Home's buttons as one compact bar, and an icon for every new row. (#2527, #2534, #2567, #2568, #2700, #2702)
- **Builds:** The 0.2.1 fixes: a card that no longer asks to build again after a good build, a game with a second program made into one .nup, mods that reach the game, Luigi's Mansion 3 and Tears of the Kingdom with their settings of 0.1.11 again, Monster Hunter Rise at the merchant, run logs with only what the player changed, What's new only while a newer build kit waits, Settings' sidebar at full height on a wide screen, and touch on MediaTek phones. (#2655 to #2659, #2661, #2664, #2669, #2673, #2678, #2681, #2684, #2717, #2719, #2803)

#### [@tapionallanaire](https://github.com/tapionallanaire) | Core team & backend developer

- **Brought to Peanuts Native:** Batman: Arkham Knight, CRISIS CORE –FINAL FANTASY VII– REUNION, Double Dragon Revive, DRAGON QUEST VII Reimagined, FANTASIAN Neo Dimension, FANTASY LIFE i: The Girl Who Steals Time, Hogwarts Legacy, NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS, NARUTO X BORUTO Ultimate Ninja STORM CONNECTIONS (US release), The Legend of Heroes: Trails beyond the Horizon, The Legend of Heroes: Trails through Daybreak II, Trails in the Sky 1st Chapter, Trails in the Sky 2nd Chapter, Xenoblade Chronicles 2, Xenoblade Chronicles 3, Xenoblade Chronicles: Definitive Edition
- **Load NSP and XCI directly:** Uncompressed files build and play in place, without a second copy. (#1183)
- **Guest Vulkan:** The presentation path for games that bring their own Vulkan renderer. (#996)
- **EGL and OpenGL ES:** Forwarded on Android and shared with NVN, for STORM CONNECTIONS. (#843, #844, #847, #850, #853)
- **Xenoblade Chronicles:** Definitive Edition, 2 and 3 on Android. Xenoblade Chronicles 2 and Definitive Edition at 60 fps. (#639 to #642, #645, #1538, #1539)
- **Graphics:** Texture and sampler handles against the executing pools, bindless handles from local memory, 64 KB packaged tiles, small layered targets that wait for their pipeline, cheaper texel buffers, and no NaN in FINAL FANTASY RESONANCE's light. (#567, #572, #785, #838, #1079, #1172)
- **Games:** Hogwarts Legacy with its thermal cap and Hogsmeade at 60 fps, the Trails games, FANTASY LIFE i, Batman: Arkham Knight's roads, and groundwork for Trails beyond the Horizon and Borderlands 3. (#513, #580, #657, #1157 to #1159, #1173)
- **Import:** An update that carries the whole game imports over a base without its own, and a game starts in a language it has. (#639, #881)
- **Tools:** Readers for Level-5 and PH3 archives, the APK built on Windows, and the pull request readiness checks. (#54, #836, #1000, #1128)
- **Games:** FINAL FANTASY TACTICS 1.2.0, Advance Wars 1+2's memory pool, the Unreal 4.27 allocator's page alignment, new versions of Trails in the Sky 1st Chapter and FANTASY LIFE i, and code builds and notes for DRAGON QUEST VII, CRISIS CORE and FANTASIAN. (#228, #231, #236, #575, #578, #579, #783, #800)
- **Host:** Occlusion and flush options, and pausing a thread that waits inside the system. (#818, #1214)
- **Graphics:** Integers read as floats on Qualcomm's driver, freed and overwritten textures in the GPU pool, compute storage images through uniform buffers, descriptors updated when an image is replaced mid-frame, copies clamped to their mip level, and occlusion counts from the first report. (#1536, #1737, #1738, #1794, #1873, #1874)
- **Builds:** Shaders found in Unreal Engine 3 packages, Oodle LZNA and Bitknit streams, Visual Concepts 2K and RAGE archives and unencrypted PAK v9 caches, code areas that flush after their control section, and the first launch's shader parts from a stated depth mode. (#1411, #1412, #1537, #1759, #1801, #1877, #2094, #2096)
- **Sound:** Audio paced to the frame rate cap with the same-core handoff on Android, and an audio clock that counts real time for a game that steps by measured time. (#1535, #1945)
- **Host:** SDK 19's symbol lookup and the offline web page's answer. (#1739, #1872)
- **Project:** Device evidence tiers for a game's pull request, and pr_ready checks the device runs a pull request links. (#2089, #2090)
- **Speed:** Less CPU work per frame for every game on the Android replay: pending GPU writes and CPU-written textures found by address, uniform copies and GPU addresses remembered per thread, placed pools not scanned again, storage buffer writes tracked within their size, and 120 Hz for a frame limit the panel has no mode for. (#3005, #3185, #3233)
- **Games:** DOOM Eternal on Android, Monster Hunter Rise at 30 fps by default, Xenoblade Chronicles: Definitive Edition's scenes and party above 30 fps, NBA 2K26's Offline MyCAREER and update 1.10, Castlevania: Belmont's Curse's frame limits and Fire Emblem Engage's water on Turnip. (#1373, #2724, #3206, #3221, #3222, #2743, #3219, #3239, #3186, #2917)
- **Sound:** A held audio update clears its frame's signal (Xenoblade Chronicles 2's menus). (#3210)

<details>
<summary><b>g0giberry</b></summary>

[github.com/g0giberry](https://github.com/g0giberry)

- **Speed:** A Vulkan series for Android: push descriptor updates that write only what changed, scoped barriers, deferred uniform updates, remembered descriptors, and the GPU clock floor under a cap. (#503 to #506, #562, #563, #1145)
- **Graphics:** Super Mario Odyssey's flashing samplers, bright flashes outdoors, DOOM's depth passes, primitive restart and geometry shaders. (#521, #978, #982, #1142, #1143)
- **Controls:** Stick anti-deadzone. (#1055)
- **Host:** Frame generation pacing, unmounting add-on content, an unfenced sync, and quieter logs. (#526, #528, #976, #1144)
- **Games:** Hyrule Warriors: Age of Calamity finds its Expansion Pass.
- **App:** The overlay shows the power draw on battery and the GPU's load and clock. (#1796)
- **Speed:** A GPU clock floor without false boosts, and shader preparation that pauses its background workers and takes bursts of new shaders in steps. (#1799, #1509, #1515)

</details>

<details>
<summary><b>elliott-groves</b></summary>

[github.com/elliott-groves](https://github.com/elliott-groves)

- **Tools:** Development builds beside the app. (#60)
- **Online play in the host:** Mario Kart 8 Deluxe signs in, matches and finishes races on Nextendo Network, Animal Crossing: New Horizons signs in and hosts, each host's certificate pinned, and network waits that never hold the game's core. The Nextendo provider is switched off for now, since Nextendo has shut down its servers, and its code stays. (#2267)
- **Host:** The command memory size read safely while another thread records (Super Smash Bros. Ultimate). (#1350)

</details>

<details>
<summary><b>dnyan007</b></summary>

[github.com/dnyan007](https://github.com/dnyan007)

- **Brought to Peanuts Native:** DRAGON BALL FIGHTERZ, DRAGON BALL: Sparking! ZERO, Stray, Viewfinder
- **Games:** DRAGON BALL: Sparking! ZERO's start and 60 fps, and Stray and Viewfinder at 60 fps. (#167, #168, #290, #379, #426)
- **Graphics:** GPU-written terrain in block-compressed textures. (#302)

</details>

<details>
<summary><b>skyhong2002</b></summary>

[github.com/skyhong2002](https://github.com/skyhong2002)

- **Brought to Peanuts Native:** STEINS;GATE RE:BOOT
- **App:** Standalone .nup updates in the library, and Prepare surviving a missed status read. (#181, #185)

</details>

<details>
<summary><b>ssv0225</b></summary>

[github.com/ssv0225](https://github.com/ssv0225)

- **Brought to Peanuts Native:** New Pokémon Snap
- **Tools:** DRPF archives, and the shader tools on Linux. (#307 to #310)

</details>

<details>
<summary><b>999sian</b></summary>

[github.com/999sian](https://github.com/999sian)

- **Brought to Peanuts Native:** Yoshi's Crafted World
- **Graphics:** Samplers by the view's format, streamed mip levels and buffer-texture classes (Yoshi's Crafted World). (#140)

</details>

<details>
<summary><b>ts-miller</b></summary>

[github.com/ts-miller](https://github.com/ts-miller)

- **Speed:** The frame rate cap in the GPU clock floor, and textures written one texel at a time without stalls. (#220, #403)
- **Graphics:** Occlusion query opcodes. (#263)
- **Games:** Metroid Dread's long black screens on loading, and games that watch textures they write.

</details>

<details>
<summary><b>shamonj03</b></summary>

[github.com/shamonj03](https://github.com/shamonj03)

- **Brought to Peanuts Native:** FINAL FANTASY (Pixel Remaster), FINAL FANTASY XII THE ZODIAC AGE, Pokémon Mystery Dungeon: Rescue Team DX
- **Graphics:** Textures filled before their first use, dual-source outputs, handles split over two words, and FINAL FANTASY XII's sharp picture. (#419, #420, #950, #951)
- **Tools:** Virtuos archives and programs embedded in a game's code. (#417, #418)

</details>

<details>
<summary><b>fireworksordie</b></summary>

[github.com/fireworksordie](https://github.com/fireworksordie)

- **Brought to Peanuts Native:** Pokémon: Let's Go, Eevee!, Pokémon: Let's Go, Pikachu!
- **Graphics:** Depth and stencil state set again in each render pass on Qualcomm's driver. (#252)

</details>

<details>
<summary><b>nomnomab</b></summary>

[github.com/nomnomab](https://github.com/nomnomab)

- **Brought to Peanuts Native:** SPY×ANYA: Operation Memories

</details>

<details>
<summary><b>danielcamilo1</b></summary>

[github.com/danielcamilo1](https://github.com/danielcamilo1)

- **The CRT filter:** Scanlines, CRT and Curved CRT, live from the in-game menu. (#397)
- **Host:** Socket waits that no longer hold up a stop of all threads. (#611)

</details>

<details>
<summary><b>gerdguerrero</b></summary>

[github.com/gerdguerrero](https://github.com/gerdguerrero)

- **Games:** Fire Emblem Engage 2.0.0's memory alignment. (#540)

</details>

<details>
<summary><b>thehobbit85</b></summary>

[github.com/thehobbit85](https://github.com/thehobbit85)

- **Import:** Games with more than 64 add-on files, files cut off in the copy named on the card, shaders on a microSD card, and solid .nsz files on every shared storage. (#689, #692, #697, #877)
- **App:** Home-screen shortcuts with the whole cover, Fill only where it works, and the console's own controls that stay connected. (#701, #874, #875)
- **Tools:** Shader libraries only with the package they were built from, and the upstream marker check. (#690, #708)
- **Builds:** Hades and the other games without shader_groups build again, Polish and Thai only for a game that can list them, and each version once in the issue forms. (#1465, #1467, #1468)
- **Import:** A file that is no dump names itself on the card, a dump whose last entry only looks cut off imports, a meta NCA that does not read says why, and Display Fill follows the build of the card you opened. The importer's check reads only inside the block. (#1319, #1561, #1563, #1928, #1935)
- **Builds:** Load NSP / XCI directly reads an archive's slices instead of copying it for each job (Super Smash Bros. Ultimate), and a guest Vulkan game's other version stops before the rewrite, with its own card (Hades). (#1929, #2294)
- **Host:** A start no longer hangs on the log lock (PICROSS S), mod ports on games played from their NSP or XCI files, and the Unreal heap's lock. (#2399, #1562, #2295)

</details>

<details>
<summary><b>zelkibuilds</b></summary>

[github.com/zelkibuilds](https://github.com/zelkibuilds)

- **Brought to Peanuts Native:** OCTOPATH TRAVELER II, TRIANGLE STRATEGY
- **Tools:** The importer and large .nup files on macOS. (#549, #1053)
- **Speed:** A game's own default frame rate at its start. (#1052)
- **Host:** Saving no longer hangs in Breath of the Wild, Super Mario Odyssey and Super Mario 3D World, multisample depth resolves and image-store passes draw right, the frame step's state page sits where it fits, and file reads keep retrying while they make progress. (#299, #1361 to #1364, #1449)

</details>

<details>
<summary><b>Tauburn42</b></summary>

[github.com/Tauburn42](https://github.com/Tauburn42)

- **Games:** Trails in the Sky 1st Chapter out of its lowest resolution. (#822)

</details>

<details>
<summary><b>Alliance-Sky</b></summary>

[github.com/Alliance-Sky](https://github.com/Alliance-Sky)

- **Brought to Peanuts Native:** Monster Hunter Stories 2: Wings of Ruin, OCTOPATH TRAVELER, Persona 4 Golden, Sea of Stars, Untitled Goose Game
- **Graphics:** Dynamic state and push descriptors on Qualcomm's driver before 512.800, and background pipelines as a recommended setting. (#767, #907, #981)
- **Speed:** Frame rates up to 120 fps in Sea of Stars and up to 60 in OCTOPATH TRAVELER, memory given back without stalls, and the memory saving mode only where it is needed. (#886, #937, #1194, #1239)
- **Games:** Persona 4 Golden's Android results.
- **Builds:** Unreal IoStore shader libraries streamed to disk, and shader results written once per batch. (#1743, #1744)
- **Controls:** The inline keyboard takes UTF-8 text. (#2383)
- **Builds:** Shader results streamed to disk while a big game's shaders are found, so Batman: Arkham Asylum and Unity games no longer run out of memory, and fewer workers after a memory abort. (#2598, #2616, #2622, #2633)
- **Speed:** OCTOPATH TRAVELER's party followers without 30 Hz jitter above 30 fps. (#1219)

</details>

<details>
<summary><b>buinghia98</b></summary>

[github.com/buinghia98](https://github.com/buinghia98)

- **Brought to Peanuts Native:** The Hundred Line -Last Defense Academy-
- **App:** Restart options as one choice, the log panel after the first frame, and caps without a variant. (#859)
- **Tools:** MVGL archives with 24-byte entries. (#751)
- **Host:** No crash on a NULL sync object (Mario + Rabbids Sparks of Hope), refused address regions in the log, and draws per shader pair in the bind log. (#724, #1289)

</details>

<details>
<summary><b>bryan-era24</b></summary>

[github.com/bryan-era24](https://github.com/bryan-era24)

- **Brought to Peanuts Native:** Cult of the Lamb, Super Smash Bros. Ultimate
- **Games:** Hyrule Warriors: Age of Calamity at 60 fps: the menu's GPU hang, cutscenes in step with their voices, and the interface's speed. (#878, #936, #964)
- **Graphics:** Cult of the Lamb's text boxes: the replay lets go of GPU-written images a newer one replaces and keeps a render target it has not drawn yet, and the picture no longer goes dark after a while of play or flashes black under the HUD. (#1992, #1993, #2065, #2652, #2667, #2720)

</details>

<details>
<summary><b>marojiro</b></summary>

[github.com/marojiro](https://github.com/marojiro)

- **Brought to Peanuts Native:** Battle Brothers, DEAD OR ALIVE Xtreme 3 Scarlet
- **Tools:** KTGL archives that carry their index. (#1244)
- **Games:** DEAD OR ALIVE Xtreme 3 Scarlet's render thread starts in the right order. (#2215)

</details>

<details>
<summary><b>aldotms89</b></summary>

[github.com/aldotms89](https://github.com/aldotms89)

- **Brought to Peanuts Native:** Resident Evil 6
- **Tools:** MT Framework archives in both forms, and the rewriter's scheduled jump tables. (#653, #654, #1031)

</details>

<details>
<summary><b>Sed-El</b></summary>

[github.com/Sed-El](https://github.com/Sed-El)

- **Brought to Peanuts Native:** Crash Bandicoot N. Sane Trilogy, THE HOUSE OF THE DEAD 2: Remake, THE HOUSE OF THE DEAD: Remake
- **Host:** Audio buffers flushed for stopped streams, and movie colours per game. (#974, #975)
- **Tools:** Alchemy archives version 12, a table base between check and load, and Devil May Cry 3 Special Edition's profile. (#793, #863, #973)

</details>

<details>
<summary><b>ridhanwara</b></summary>

[github.com/ridhanwara](https://github.com/ridhanwara)

- **Brought to Peanuts Native:** DreadOut 2, MotoGP 25
- **Graphics:** Block-compressed copies only when a read needs them. (#824)

</details>

<details>
<summary><b>darth0n3</b></summary>

[github.com/darth0n3](https://github.com/darth0n3)

- **Brought to Peanuts Native:** Ōkami HD

</details>

<details>
<summary><b>Filip722</b></summary>

[github.com/Filip722](https://github.com/Filip722)

- **Brought to Peanuts Native:** Bluey: The Videogame, Donkey Kong Country: Tropical Freeze, Doraemon Story of Seasons, Doraemon Story of Seasons: Friends of the Great Kingdom, K-Pop Rising - Dream to Shine, Katamari Damacy REROLL, Mario vs. Donkey Kong, Mighty Morphin Power Rangers: Rita's Rewind, Once Upon a Katamari, Paper Mario: The Thousand-Year Door, Story of Seasons: A Wonderful Life, Story of Seasons: Friends of Mineral Town, We Love Katamari REROLL + Royal Reverie
- **Speed:** Attachment checks reused within a draw, and descriptor updates only for what was removed. (#1054, #1059)
- **App:** The library keeps its place, its cover and the controller's focus when you come back from a game's page. (#1912)
- **Builds:** Needle shaders read from PACx405 archives.
- **Graphics:** Pokémon Sword's opening crowd at 60 fps, and compressed render targets past 16 shapes. (#2209, #2382)
- **Host:** RAM disks mount again after an unmount, so Paper Mario: The Thousand-Year Door goes on past the Glitz Pit. (#1871)
- **Speed:** No submit scans before a list records a fence, no mesh shader keys formatted with the filter off, and frame generation that no longer waits forever after a rejected frame. (#1593, #2963, #2965)
- **Builds:** Early Unreal version 8 paks, Telltale shader archives, modules in LZ4 containers (Super Mario Sunshine), Unreal shared shader paks only through their decoder (Pikmin 4), Breath of the Wild's clip depth, and Minecraft: Story Mode's thread stacks. (#1395, #1397, #2867, #2113, #1990, #1398)

</details>

<details>
<summary><b>ddagent</b></summary>

[github.com/ddagent](https://github.com/ddagent)

- **Brought to Peanuts Native:** Mega Man Star Force Legacy Collection
- **Graphics:** Virtual-pool buffers across the GPU and CPU paths. (#883)
- **Host:** The two-part gesture call. (#912)
- **Games:** Mega Man Star Force Legacy Collection's launch crash in 0.1.10. (#1527)
- **Builds:** Oodle Kraken streams with up to 63 entropy arrays, and games made of several programs as one card. (#2368, #2370)
- **Graphics:** Assassin's Creed Brotherhood and Revelations on the Vulkan replay: a BindProgram record keeps its own program, a handle that is no record is left out, a new swapchain after three acquire timeouts, and NVN's event memory getters. (#2037, #2038, #2126, #2127)

</details>

<details>
<summary><b>ArchOwlen</b></summary>

[github.com/ArchOwlen](https://github.com/ArchOwlen)

- **Project:** The first issue and discussion forms. (#5)

</details>

<details>
<summary><b>rossmessing</b></summary>

[github.com/rossmessing](https://github.com/rossmessing)

- **Brought to Peanuts Native:** BALL x PIT, Broforce, Brotato, Dead Cells, Hollow Knight, Hollow Knight: Silksong, Iconoclasts, Inscryption, Is This Seat Taken?, Pepper Grinder, TUNIC
- **Import:** Good dumps with unused hash levels are no longer called damaged. (#1149)
- **Host:** Touch history as on the console, the window's origin, the .hvp shader reader (groundwork for Brotato), and a game's own error text that no longer keeps the log open. (#1062, #1274 to #1276)
- **Tools:** The control interface asks a game to stop itself, and answers the in-game menus question. (#2304, #2305)
- **Host:** A .nup that holds one program alone starts (Hotline Miami). (#2531)
- **App:** A collection whose games' updates hold their whole program gets a card for each game (Hotline Miami Collection). (#2710)
- **Host:** Hotline Miami Collection's play history key without a user. (#1715)

</details>

<details>
<summary><b>raptaml</b></summary>

[github.com/raptaml](https://github.com/raptaml)

- **Brought to Peanuts Native:** Metroid Prime Remastered
- **Graphics:** Metroid Prime Remastered's fog and holograms, in every game that uses the same. (#924, #926)
- **Host:** H.264 movies with pictures that share a packet. (#1252)

</details>

<details>
<summary><b>ydorb-design</b></summary>

[github.com/ydorb-design](https://github.com/ydorb-design)

- **Brought to Peanuts Native:** ASTLIBRA Revision, GrimGrimoire OnceMore
- **Graphics:** Short ranges of their own for small descriptor pools. (#895)

</details>

<details>
<summary><b>aaron4567891-prog</b></summary>

[github.com/aaron4567891-prog](https://github.com/aaron4567891-prog)

- **Brought to Peanuts Native:** Crash Bandicoot 4: It's About Time, Donkey Kong Country Returns HD, Mario & Luigi: Brothership
- **Host:** Movies in decode order with low latency, and Pokémon Scarlet and Violet's pace. (#998, #1308)
- **Mods:** More memory for large mods in Pokémon Shining Pearl. (#1007)
- **Tools:** Groundwork for Spyro Reignited Trilogy. (#1309, #1310)
- **Builds:** Sonic Generations, the second game of SONIC X SHADOW GENERATIONS, gets its build kit, the full scan of an Unreal game no longer reads its paks whole, and a game whose capture start misses a few shaders keeps its pack (ASTLIBRA). (#2630, #2666, #2744)
- **Saves folder:** One folder for every game's save, which sync apps and save editors can reach. (#1770)

</details>

<details>
<summary><b>delusional-png</b></summary>

[github.com/delusional-png](https://github.com/delusional-png)

- **Brought to Peanuts Native:** Dispatch
- **Mods:** A code mod whose rtld sits beside main is taken whole. (#2116)
- **Mods:** Mods of a game added with the file picker reach the game, and a mod zip with a readme or a __MACOSX folder unpacks right. (#2636)
- **Builds:** Shaders found in Crystal Dynamics' .tiger sets and in older Unreal Engine paks. (#1438, #1852)
- **Host:** Friend lists for games that ask without a user, and an option that frees placed memory only after the GPU is done with it. (#1431, #1851)
- **Graphics:** A game option that turns feedback loops off (Tomb Raider: Definitive Edition). (#1974)

</details>

<details>
<summary><b>joonhyuk</b></summary>

[github.com/joonhyuk](https://github.com/joonhyuk)

- **Brought to Peanuts Native:** FINAL FANTASY RESONANCE (Asian release)

</details>

<details>
<summary><b>zeedif</b></summary>

[github.com/zeedif](https://github.com/zeedif)

- **Brought to Peanuts Native:** PICROSS S, PICROSS S GENESIS & Master System edition, PICROSS S2, PICROSS S3, PICROSS S4, PICROSS S5, PICROSS S6, PICROSS S7, PICROSS S8, PICROSS S9
- **Host:** Play statistics without a user, so PICROSS S4 to S9 start. (#1064)
- **App:** PanVK faux123 on the Immortalis-G925 in the GPU driver page. (#2449)

</details>

<details>
<summary><b>andradereyes</b></summary>

[github.com/andradereyes](https://github.com/andradereyes)

- **Speed:** The Vulkan replay's hot paths, and a frame rate cap that holds at once when it changes. (#1248, #1254)
- **Controls:** Rumble, and the focus after pause and continue. (#1245, #1246)
- **Games:** Pokémon Legends: Z-A's physics timing. (#1247)
- **App:** Home's split pane stays at the top through a theme switch. (#2123)
- **App:** One console language for every game, in Settings › System. (#1282)

</details>

<details>
<summary><b>vhoxha08</b></summary>

[github.com/vhoxha08](https://github.com/vhoxha08)

- **Crash-safe saves:** A save is written in place with a recovery journal, and only changed files are copied. (#732, #733)

</details>

<details>
<summary><b>2435520275</b></summary>

[github.com/2435520275](https://github.com/2435520275)

- **Graphics:** A sampler table for every pool's span. (#1002)
- **Tools:** LINKDATA archives with their own index. (#1004)

</details>

<details>
<summary><b>bombastompa</b></summary>

[github.com/bombastompa](https://github.com/bombastompa)

- **Brought to Peanuts Native:** Monster Hunter Rise
- **Graphics:** Combined-handle tables beyond 32 entries. (#1167)
- **Tools:** Compressed Retro shader records (Metroid Prime). (#1163)
- **Graphics:** The texture builder's stored swizzle (Metroid Prime 4: Beyond). (#1166)

</details>

<details>
<summary><b>catmona</b></summary>

[github.com/catmona](https://github.com/catmona)

- **Mods:** Code mods across modules at every frame rate, and a mod's copy of a variant's file. (#635, #685)

</details>

<details>
<summary><b>Eduard-Golub</b></summary>

[github.com/Eduard-Golub](https://github.com/Eduard-Golub)

- **Graphics:** Frame generation without black bands, and type-2 texture handles (The Witcher 3). (#772, #1114)

</details>

<details>
<summary><b>kenccc</b></summary>

[github.com/kenccc](https://github.com/kenccc)

- **Graphics:** Raw image views per game. (#1106)
- **Tools:** EA archives, groundwork for FIFA 18. (#1105)

</details>

<details>
<summary><b>ltkien0105</b></summary>

[github.com/ltkien0105](https://github.com/ltkien0105)

- **Brought to Peanuts Native:** Ori and the Blind Forest: Definitive Edition
- **Graphics:** Shader keys of copied programs and blending that keeps no NaN (Ori and the Will of the Wisps). (#914, #1211)
- **Tools:** bananative.ps1 hands a whole word to the tool. (#1633)
- **Games:** Ori and the Will of the Wisps starts on Qualcomm's driver and no longer crashes at the start, with a host lock a game's own code lacks. (#1212, #1213)
- **Graphics:** Compute shaders that pin a subgroup size no longer crash Qualcomm's driver. (#2705)

</details>

<details>
<summary><b>trefeon</b></summary>

[github.com/trefeon](https://github.com/trefeon)

- **Import:** Shaders in a game's DLC. (#1032)
- **Graphics:** The vertex input retype skips literal SPIR-V operands (Mario Kart 8 Deluxe and Super Mario Odyssey shaders). (#2229)

</details>

<details>
<summary><b>arlomonroe</b></summary>

[github.com/arlomonroe](https://github.com/arlomonroe)

- **Tools:** The Mac host builds and boots again. (#1278)
- **Tools:** DM_CTL drives another local player. (#1297)

</details>

<details>
<summary><b>beep124214eaw</b></summary>

[github.com/beep124214eaw](https://github.com/beep124214eaw)

- **Play beside other apps' sound:** Music or a video goes on while a game runs. (#819)
- **Graphics:** Occlusion queries finish on the completion thread. (#2390)

</details>

<details>
<summary><b>darkwuta</b></summary>

[github.com/darkwuta](https://github.com/darkwuta)

- **Speed:** Opt-in host frame pacing and handoff. (#969)

</details>

<details>
<summary><b>Ezequiel-CE</b></summary>

[github.com/Ezequiel-CE](https://github.com/Ezequiel-CE)

- **Games:** DRAGON BALL: Sparking! ZERO 2.0.76 at 60 fps. (#1086)

</details>

<details>
<summary><b>frankzzz</b></summary>

[github.com/frankzzz](https://github.com/frankzzz)

- **Games:** ANIMAL WELL's Android results. (#1080)

</details>

<details>
<summary><b>jhuerta27</b></summary>

[github.com/jhuerta27](https://github.com/jhuerta27)

- **Brought to Peanuts Native:** Mario + Rabbids Kingdom Battle
- **Games:** Mario + Rabbids Kingdom Battle's Android results. (#1238)

</details>

<details>
<summary><b>JoeGeC</b></summary>

[github.com/JoeGeC](https://github.com/JoeGeC)

- **Games:** Fire Emblem: Three Houses without black flickering tiles. (#833)

</details>

<details>
<summary><b>nckstwrt</b></summary>

[github.com/nckstwrt](https://github.com/nckstwrt)

- **Graphics:** Depth textures drawn through a colour view (Luigi's Mansion 3). (#1119)

</details>

<details>
<summary><b>Shape6253</b></summary>

[github.com/Shape6253](https://github.com/Shape6253)

- **Tools:** ZIP packages with mixed path separators. NeoStation artwork for Switch games, and short tools and deferred Prepare starts one at a time. (#1268, #1434, #2296)
- **Games:** Alien: Isolation starts: the display service opens the "Default" display by name. (#1259)
- **Import:** Builds directly from plaintext NSP files. (#2298)

</details>

<details>
<summary><b>SolberLight</b></summary>

[github.com/SolberLight](https://github.com/SolberLight)

- **Tools:** Unreal updates that delete files. (#1264)

</details>

<details>
<summary><b>Unknown15u</b></summary>

[github.com/Unknown15u](https://github.com/Unknown15u)

- **Tools:** Snowdrop shader caches. (#1005)

</details>

<details>
<summary><b>virizar</b></summary>

[github.com/virizar](https://github.com/virizar)

- **Brought to Peanuts Native:** Mario Tennis Aces
- **Host:** Movies of older SDK 4 games. (#1302)
- **Host:** Mario Golf: Super Rush's boot NRO, its movies with SDK 11's priority, and linear textures copied back per run of rows. (#1405, #1417, #1507)

</details>

<details>
<summary><b>JosiahHumphrey</b></summary>

[github.com/JosiahHumphrey](https://github.com/JosiahHumphrey)

- **Brought to Peanuts Native:** Steven Universe: Save the Light, Steven Universe: Unleash the Light

</details>

<details>
<summary><b>pd-phuc</b></summary>

[github.com/pd-phuc](https://github.com/pd-phuc)

- **Brought to Peanuts Native:** Melatonin

</details>

<details>
<summary><b>murizada1</b></summary>

[github.com/murizada1](https://github.com/murizada1)

- **Brought to Peanuts Native:** Batman: Arkham Asylum, Burnout Paradise Remastered, Outer Wilds
- **Graphics:** Room past the command encoder's ring for Qualcomm's driver. (#2372)
- **App:** A default picture for a user without one, so Burnout Paradise Remastered goes on after its intro. (#2584)
- **Speed:** Three CPU costs of the Vulkan replay that Batman: Arkham Asylum found, cut. (#2307)

</details>

<details>
<summary><b>trustworthytroi</b></summary>

[github.com/trustworthytroi](https://github.com/trustworthytroi)

- **Brought to Peanuts Native:** INSIDE

</details>

<details>
<summary><b>Coolaaron88</b></summary>

[github.com/Coolaaron88](https://github.com/Coolaaron88)

- **Brought to Peanuts Native:** Rhythm Heaven Groove

</details>

<details>
<summary><b>Kyss007</b></summary>

[github.com/Kyss007](https://github.com/Kyss007)

- **Brought to Peanuts Native:** Mario vs. Donkey Kong
- **Games:** Updates for Pikmin 4 (2.0.0), Super Mario Odyssey (1.3.0) and Super Mario Bros. Wonder (1.2.0), and Mario vs. Donkey Kong checked on Android. (#2192, #2194, #2216, #2243)

</details>

<details>
<summary><b>stiben7</b></summary>

[github.com/stiben7](https://github.com/stiben7)

- **Brought to Peanuts Native:** Monster Hunter Rise
- **Controls:** The text input box: the game's A confirms and its B cancels. (#1234)
- **Graphics:** A storage buffer over several runs of a pool is bound as one. (#2398)
- **Builds:** TT Games DAT archives with index version -12 (LEGO DC Super-Villains), Unity 5.5 layouts (Ben 10), and Unreal paks kept away from Big Ant's reader (Biomutant). (#2233, #2247, #2237)

</details>

<details>
<summary><b>KylerN45</b></summary>

[github.com/KylerN45](https://github.com/KylerN45)

- **Brought to Peanuts Native:** DRAGON QUEST I & II HD-2D Remake
- **Speed:** Patches that only limit the frame rate follow the cap you picked. (#1550)
- **Games:** Hyrule Warriors: Definitive Edition's menus and Adventure cursor in step at 30 fps and the other frame limits. (#1551)

</details>

<details>
<summary><b>giftederic</b></summary>

[github.com/giftederic](https://github.com/giftederic)

- **Brought to Peanuts Native:** DRAGON QUEST I & II HD-2D Remake
- **Builds:** Stripped Unity 2020.1 shader type trees (the Danganronpa games). (#2836)

</details>

<details>
<summary><b>tarikbc</b></summary>

[github.com/tarikbc](https://github.com/tarikbc)

- **Saves:** Import save finds the game's save inside a Switch emulator's save folder. (#1286)

</details>

<details>
<summary><b>FrenklinFish</b></summary>

[github.com/FrenklinFish](https://github.com/FrenklinFish)

- **Games:** DRAGON BALL FighterZ builds update 1.33 and draws at your screen's shape, its UI laid out for it. (#1521)

</details>

<details>
<summary><b>IbrahimMohamedAbouHalima</b></summary>

[github.com/IbrahimMohamedAbouHalima](https://github.com/IbrahimMohamedAbouHalima)

- **Controls:** Sticks under your thumb and a camera that turns with a swipe on the on-screen controller. (#2421)

</details>

<details>
<summary><b>SeverusQT</b></summary>

[github.com/SeverusQT](https://github.com/SeverusQT)

- **Mods:** CTGP Deluxe's 16 extra cups back in Mario Kart 8 Deluxe on every start. (#2625)
- **Import:** Load NSP / XCI directly where the phone refuses to rename the import's folder, and Bayonetta 3 with its update imports again. (#2547, #2852)
- **Project:** Tests that pass on Linux and Windows, and the FAQ's answer for the Thor's keyboard under the companion. (#2606 to #2610)
- **Builds:** A Frostbite game whose tables do not fit its files ends as a damaged game file (EA SPORTS FC 27), and the FAQ's answer for a GPU driver built for a newer Android. (#2631, #2639, #2856)

</details>

<details>
<summary><b>mooneyes299</b></summary>

[github.com/mooneyes299](https://github.com/mooneyes299)

- **App:** Kingdom Hearts HD 1.5+2.5 ReMIX on the phone: a card for each game of a .nup of several games, and the phone builds a collection's games from a .nup or from its NSP. (#2626, #2683)

</details>

<details>
<summary><b>JohnnyM93</b></summary>

[github.com/JohnnyM93](https://github.com/JohnnyM93)

- **Speed:** A refresh rate the game's frame rate divides evenly, whole frame steps that keep the game clock at real time, sound that follows the frame step (Super Mario Bros. Wonder), and less replay work: the completion thread, the upload query, the mesh look-ahead and shader-code pool lookups only when they are needed. (#1553, #2741, #3223, #1600, #1616, #1617)

</details>

<details>
<summary><b>CerberusRev</b></summary>

[github.com/CerberusRev](https://github.com/CerberusRev)

- **Graphics:** Linear NVN texture rows written on Android (Tsukihime's black movies). (#1433)

</details>

<details>
<summary><b>blocker-3</b></summary>

[github.com/blocker-3](https://github.com/blocker-3)

- **Sound:** Opus voices and music no longer quiet and muffled (Minecraft Dungeons). (#2144)
- **Graphics:** A block-compressed texture read back decoded (FINAL FANTASY VI's world map on the second screen). (#1641)

</details>

<details>
<summary><b>EctoInkDev</b></summary>

[github.com/EctoInkDev](https://github.com/EctoInkDev)

- **Builds:** MT Framework ARC version 9 and headed SPK records (Resident Evil HD Remaster). (#1705)

</details>

<details>
<summary><b>tronzop</b></summary>

[github.com/tronzop](https://github.com/tronzop)

- **Graphics:** Texture upload parts claimed against the active batch, a race in parallel uploads. (#2282)

</details>

<details>
<summary><b>AlexanderOttenhoff</b></summary>

[github.com/AlexanderOttenhoff](https://github.com/AlexanderOttenhoff)

- **Saves:** Saves on shared storage copy only what changed. (#3194)

</details>

<details>
<summary><b>GeigeeTech</b></summary>

[github.com/GeigeeTech](https://github.com/GeigeeTech)

- **Builds:** Zstd blocks in Unreal paks (BRAVELY DEFAULT II). (#2858)

</details>

<!-- PEANUTS end: the contributors -->

### License <!-- PEANUTS -->

The project is licensed GPL-3.0-or-later. Bundled components keep their own licenses: see `android/NOTICE.md` and
`dm/third_party/README.md`.
