# Sources

What this project says about the game comes from the ROM: from its code, from its data, and from runs of the game under an emulator.
No other disassembly of the game was used. General knowledge of the machine (65816, SPC700, PPU, DMA, BRR) is common and public.

A new fact from outside gets a line here, with the address of the page and what in the ROM confirms it.

| Fact | Page | Confirmed by |
|---|---|---|
| The packer is the LZSS program of H. Okumura, with its ring and its binary trees | general knowledge of the public program `LZSS.C` (1989); no page was opened | `python tools/formats/packing.py verify`: 1,181 of 1,186 blocks come out byte for byte |
| The form of TMX and TSX files: layers, tilesets, properties, cells as CSV or Base64 | general knowledge of the public format of the editor Tiled (doc.mapeditor.org, "TMX Map Format"); no page was opened | nothing in the ROM: it is the form of our files only |
