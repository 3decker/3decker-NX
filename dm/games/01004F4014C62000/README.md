# Stranded Deep (01004F4014C62000)

> **3decker-NX:** profile from [BBlueSkyy's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/4223fe0e/dm/games/01004F4014C62000) (4223fe0e, by BBlueSkyy; GPL-3.0-or-later). **Players' reports are mixed (1 that it works, 1 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the update 1.03 (`v196608`) is accepted.

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.

Provisional Android profile for update 1.03 (v196608), Unity 2019.4.28f1 IL2CPP, Nintendo SDK 11.4.3, NVN and FMOD. Build IDs and the 16 MiB system resource are taken from the update ExeFS and NPDM. The SDK and movie subsdk match the registered Brilliant Diamond 1.3.0 modules. Initial memory layout follows the virtual-address profile rule; actual memory requests have not been measured.

The RomFS lists Unity serialized assets under Data/. Shader extraction and translation have not been verified; no reference shader tables or PSO capture are claimed yet. Included only in the experimental Android build. No game assets or keys are included.

First on-device validation: import base v0 and update v196608 together. The update RomFS includes `Data/Managed/Metadata/global-metadata.dat`, `Data/globalgamemanagers.assets`, `Data/resources.assets`, and `Data/sharedassets0.assets` through `Data/sharedassets5.assets`. Record the actual split results (`shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, `pso_pairs.tsv`) before accepting a reference map. Keep the existing strict comparison for registered profiles; do not substitute an empty reference map. Record the selected Vulkan driver and the first runtime log after a successful pack.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Mali-G615 MC6), app 2.1.0. The longest run is of 8 minutes. #6328.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 1 report**: 1 that it closed or got stuck. 1 device model sent only problems.
