"""Thumb code for the a32 translator, for the games whose profile has `a32_thumb on` (game.tsv). It runs dm/tools/a32 as it is and adds to what it
gives, so nothing in that folder changes: its sources are part of the key of every 32-bit game's prepared modules, and a change there would have all of
them prepared again. This folder's sources are part of the key of the games with the row only (pack_android.py a32_key, RewriteKey.a32Key)."""
