# Game editions (round 46, study V0)

Study of the six executables of DJMAX Portable 3 that exist in the wild, to decide how the project supports "every edition". Nothing
here is game data: addresses, sizes, counts and yes/no findings only. The scripts are in `scripts/edition_study/`; they read the
player's discs (read-only) and write only to `~/es-v0/<edition>/` (override with `ES_V0`).

| Key | Source | DISC_ID | SFO DISC_VERSION / APP_VER | Executable | Decrypts |
|---|---|---|---|---|---|
| kr100 | KR disc | ULKS46236 | 1.08 / 01.00 | 1,057,680 B (~PSP), module 1,057,333 B | yes |
| kr102 | KR 1.02 update `PBOOT.PBP` | ULKS46236 | 1.01 / 01.02 | 1,067,824 B (module 1,065,421 B) | yes, with the patched `pspdecrypt` (section 10) |
| jp101 | JP disc | ULJM05836 | 1.01 / 01.00 | 1,070,304 B (module 1,069,965 B) | yes |
| us101d | US disc (the plan's "US 1.00") | ULUS10538 | 1.01 / 01.00 | 1,057,248 B (module 1,056,909 B) | yes |
| us101u | US 1.01 update `PBOOT.PBP` | ULUS10538 | 1.00 / 01.01 | 1,067,344 B (module 1,064,933 B) | yes, same (section 10) |
| us200 | US PSN 2.00 (decrypted ISO) | ULUS10538 | 2.00 / 02.00 | 1,067,728 B (module 1,067,389 B) | yes |

Every disc also carries `PSP_GAME/SYSDIR/BOOT.BIN`, which is the decrypted module (same size as the pspdecrypt output).

## Method

1. `s1_extract.py`: ISO9660 walk (launcher's `Iso9660`), PARAM.SFO, TPA headers, `pspdecrypt` (separate process) and
   `launcher/es_prxreloc.py` on each executable; a `PBOOT.PBP` is split by its header and its `DATA.PSP` decrypted the same way.
2. `s2_recomp.py`: `allegrexrecomp funcs` and `emit` (psprecomp unchanged) plus a `clang -fsyntax-only` of every generated file.
3. `s3_match.py` (with `sig.py`, `hostaddrs.py`): equivalent of every address the host uses, by signature (below).
4. `s4_tpa.py`, `s7_compare.py`: TPA containers (header, entries, SHA-1 of each entry kept outside the repo) and updates.
5. `s5_save.py`: what the code says about the save. `s6_anticopy.py`: the disc check per edition.
6. `s8_report.py`: the tables of this file.

Reproduction: `python3 s1_extract.py && python3 s2_recomp.py && python3 s3_match.py && python3 s4_tpa.py && python3 s7_compare.py`
(about 6 minutes, most of it hashing the discs). Round 46b adds `s9_updiff.py`, `s10_updwhat.py`, `s11_updtpa.py` (section 10).

## 1. Decrypting and recompiling

| Edition | decrypt | relocations (applied / total) | functions | emit | generated files | syntax check |
|---|---|---|---|---|---|---|
| kr100 | ok | 4757 / 27358 | 5612 | ok | 90 + header, byte-identical to the project's `build/gen` | 90 of 90 |
| jp101 | ok | 4788 / 28041 | 5640 | ok | 91 | 91 of 91 |
| us101d | ok | 4757 / 27345 | 5616 | ok | 90 | 90 of 90 |
| us200 | ok | 4780 / 27975 | 5633 | ok | 91 | 91 of 91 |
| kr102 (patched pspdecrypt, 46b) | ok | 4801 / 27601 | 5632 | ok | 90 | 90 of 90 |
| us101u (patched pspdecrypt, 46b) | ok | 4801 / 27588 | 5642 | ok | 91 | 91 of 91 |

With the kit's own `pspdecrypt` the two updates do not decrypt (first study, round 46); see section 10 for the cause and the fix.

- The four decryptable executables recompile with the unchanged `allegrexrecomp`, with no new instruction or seed problem
  (VFPU traps stay at 0.04 %). Nothing new is needed in the recompiler for them. (Compiling the C with the kit and running was
  not done: the host's `--wrap` list is KR-only, so the link would fail by design.)
- JP and PSN 2.00 produce one more file than KR/US (91 vs 90 C units): the code is bigger.
- Import tables: JP and US disc import exactly the same 195 firmware NIDs as KR. **PSN 2.00 drops `sceIoIoctl` (0x63632449) and adds
  `__sceSasSetPause` (0x787D04D5)**, which the HLE already registers. So PSN 2.00 has no raw disc ioctl, hence no anti-copy.
- **The two update executables do not decrypt with the kit's `pspdecrypt` (fixed in round 46b, section 10).** `pspdecrypt` (the kit's copy) knows the tag `0x2E5E10F0` but its type 2, 5 and 6
  SHA-1 checks all fail (debug build of a scratch copy confirmed: three SHA-1 mismatches, no KIRK error). `allegrexrecomp decrypt`
  needs a key file the project does not ship. What is known without decrypting (the ~PSP header, `allegrexrecomp info`):
  both updates are DJMAX modules of 1,065,421 B (KR) and 1,064,933 B (US), i.e. +8,088 B and +8,024 B of module over the disc
  executable (+0.8 %), entry points moved by +0x10C4 (KR) and +0x104C (US). The US PSN 2.00 module is +10,480 B over the US disc.
  Whether the update executable equals PSN 2.00 minus something cannot be said. Round 47 or 50 needs a decrypting `pspdecrypt` (newer
  upstream, or a fix of the type for this tag) before anything else about the updates.

## 2. Host addresses by signature

What the host uses in KR 1.00: the 18 `--wrap=psp_func_<addr>` of `game/CMakeLists.txt` and every hex literal in the code of
`game/*.c` (comments stripped; masks and sizes removed by hand) that is an address: 74 distinct values (18 wraps, 29 code addresses
such as return addresses and call sites, 13 data addresses, 14 struct offsets). The ~250 constants of the plan include addresses
that only appear in comments; those document the code and are not used by it. Any other function the host reaches by address is not
in `game/` (e.g. psprecomp's `g_disc_lba`, section 4).

Function match (KR function to target function). The recompiler's function list holds entry points that sit inside a bigger routine,
so continuation pieces were merged first (5612 pieces become 3249 routines in KR). Signature: the instruction words with `j`/`jal`
targets, `lui` immediates and every immediate that uses a `lui`-built register masked (relocations); struct offsets and branch
offsets stay. Order of attempts: identical bytes and unique; identical bytes told apart by the masked bytes of the callees;
identical bytes with several candidates, taken in link order (`ambiguous`, N candidates, unverified); 3-gram Jaccard of the
instruction skeleton >= 0.80 with a margin (`similar`); between the targets of the neighbouring unique matches in link order
(`bracket`); same ordered callees (`callees`). Addresses inside a function go through a `difflib` alignment; a return address
is also checked against the call context (the `jal` two words before must call the function matched to the KR callee).
Data addresses follow the instructions that build them (`lui`+`addiu`/`ori`/load/store) and vote; a table reached only through a
nearby base uses the shift of those references. A struct offset is `stable` when aligned memory instructions with the same
operation and registers keep the immediate.

Functions (KR to target; the `functions` column is the target's own routine count after merging, KR has 3249):

| Edition | functions | identical bytes, unique | identical bytes, told apart by callees | identical bytes, several candidates (link order) | similar | bracketed or by callees | no match |
|---|---|---|---|---|---|---|---|
| JP 1.01 | 3268 | 2221 | 114 | 496 | 196 | 89 | 133 |
| US 1.00 (disc) | 3249 | 2454 | 120 | 498 | 153 | 16 | 8 |
| US PSN 2.00 | 3267 | 2192 | 114 | 492 | 210 | 92 | 149 |

Host addresses (unique = identical bytes or a clear majority of references; ambiguous = identical bytes in several places, picked by
link order; approximate = no identical function, one clear candidate; review = approximate and the call context differs; none):

| Edition | wraps (18) | code addresses | data addresses | struct offsets | total unique | ambiguous | approximate | review | none |
|---|---|---|---|---|---|---|---|---|---|
| JP 1.01 | 14/18 | 10/29 | 13/13 | 14/14 | 51 | 1 | 13 | 7 | 2 |
| US 1.00 (disc) | 15/18 | 26/29 | 13/13 | 14/14 | 68 | 1 | 5 | 0 | 0 |
| US PSN 2.00 | 14/18 | 10/29 | 13/13 | 14/14 | 51 | 1 | 13 | 7 | 2 |

Total host addresses and offsets measured: 74 (18 wraps).

Findings:

- **US disc vs KR**: 3072 of 3249 routines (94.5 %) have identical bytes (2454 unique, 120 told apart by callees, 498 with several
  candidates); the .data/.bss globals all move by the same shift (-0x140; the rodata strings by -0x108..-0x140), the code by a smooth
  drift; 68 of 74 addresses are unique, the other 6 are approximate/ambiguous and need a look. The table-per-edition
  approach is therefore cheap here; a search by signature at prepare time would find 68 of 74 alone.
- **JP and PSN 2.00 vs KR**: the two behave the same (51 unique of 74; identical-byte routines 2831 / 2798 of 3249, 87 % / 86 %). The data addresses (13/13) all map with one constant shift per
  edition (JP +0x1C08 in .data; PSN +0x13C8) because the .data layout is the same, only moved. The code addresses that fail sit in
  the Fever/speed list (0x255xx), the result-screen unlock code (0x413xx..0x432xx, 7 return addresses flagged `review`: the
  unlock-message skips of `guest_patches.c` have to be redone by hand) and the wraps of 0x163C (message window, `none`), 0x7F438
  (PackManager remove, `none` in JP/PSN) and 0x7718C (ambiguous). The same code regions changed between KR and PSN 2.00 as between KR
  and JP, so PSN 2.00 and JP share a code lineage newer than the KR/US discs.
- Struct offsets (lane+0x1940/0x1944/0x1948, judge+0x20/0x55C/0x560, +0x148/+0x14C, +0x810..0x818): kept in all three. 0x12B0 and
  0x12B4 (the judgment line y) have one aligned function in each edition (including the US disc) where the immediate differs: look at
  it in round 48.
- Anything classed approximate must be confirmed by running (the capture/score routes), not by this study.

Per address (target is the equivalent address in that edition; `same` = offset unchanged):

| KR 1.00 | kind | JP 1.01 | US 1.00 (disc) | US PSN 2.00 |
|---|---|---|---|---|
| `0x14` | off | same (see note) | same | same (see note) |
| `0x20` | off | same (see note) | same (see note) | same (see note) |
| `0x148` | off | same | same | same |
| `0x14c` | off | same (see note) | same | same (see note) |
| `0x55c` | off | same | same | same |
| `0x560` | off | same | same | same |
| `0x810` | off | same | same | same |
| `0x814` | off | same | same | same |
| `0x818` | off | same | same | same |
| `0x12b0` | off | same (see note) | same (see note) | same (see note) |
| `0x12b4` | off | same (see note) | same (see note) | same (see note) |
| `0x163c` | wrap | none (none) | `0x163c` | none (none) |
| `0x1940` | off | same | same | same |
| `0x1944` | off | same | same | same |
| `0x1948` | off | same | same | same |
| `0x17e90` | wrap | `0x180f0` | `0x17ec4` | `0x17950` |
| `0x17f04` | wrap | `0x18164` | `0x17f38` | `0x179c4` |
| `0x1b40c` | wrap | `0x1b690` (approx.) | `0x1b440` (approx.) | `0x1aef0` (approx.) |
| `0x20580` | text | `0x20944` | `0x205b4` | `0x201a4` |
| `0x210d4` | text | `0x21480` (approx.) | `0x21108` | `0x20ce0` (approx.) |
| `0x2456c` | text | `0x24938` | `0x245a8` | `0x24198` |
| `0x24580` | text | `0x2494c` | `0x245bc` | `0x241ac` |
| `0x25184` | text | `0x255c0` (approx.) | `0x251c0` | `0x24e20` (approx.) |
| `0x251a4` | text | `0x255e0` (approx.) | `0x251e0` | `0x24e40` (approx.) |
| `0x2531c` | text | `0x2575c` (approx.) | `0x25358` | `0x24fbc` (approx.) |
| `0x2533c` | text | `0x2577c` (approx.) | `0x25378` | `0x24fdc` (approx.) |
| `0x255c0` | text | `0x25a0c` (approx.) | `0x255fc` | `0x2526c` (approx.) |
| `0x255f0` | text | `0x25a3c` (approx.) | `0x2562c` | `0x2529c` (approx.) |
| `0x27cbc` | text | `0x280dc` | `0x27cf8` | `0x2793c` |
| `0x2d320` | wrap | `0x2d904` | `0x2d35c` | `0x2d0ec` |
| `0x2d618` | wrap | `0x2dbfc` | `0x2d654` | `0x2d3e4` |
| `0x2d7b0` | text | `0x2dd94` | `0x2d7ec` | `0x2d57c` |
| `0x30df0` | text | `0x313fc` (approx.) | `0x30e2c` (approx.) | `0x30be4` (approx.) |
| `0x30ea4` | text | `0x314b0` (approx.) | `0x30ee0` (approx.) | `0x30c98` (approx.) |
| `0x31188` | text | `0x31794` | `0x311c4` | `0x30f88` |
| `0x312f0` | text | `0x318fc` | `0x3132c` | `0x310f0` |
| `0x319f8` | text | `0x32004` (approx.) | `0x31a34` (approx.) | `0x317f8` (approx.) |
| `0x413a8` | text | `0x41aa0` (review) | `0x413e4` | `0x412b0` (review) |
| `0x413fc` | text | `0x41af8` (review) | `0x41438` | `0x41308` (review) |
| `0x4142c` | text | `0x41b2c` (review) | `0x41468` | `0x4133c` (review) |
| `0x42064` | wrap | `0x4276c` | `0x420a0` | `0x41f7c` |
| `0x43028` | text | `0x43734` (review) | `0x43064` | `0x42f44` (review) |
| `0x430dc` | text | `0x437ec` (review) | `0x43118` | `0x42ffc` (review) |
| `0x430fc` | text | `0x43810` (review) | `0x43138` | `0x43020` (review) |
| `0x4321c` | text | `0x43940` (review) | `0x43258` | `0x43150` (review) |
| `0x4326c` | text | `0x43994` (approx.) | `0x432a8` | `0x431a4` (approx.) |
| `0x43c7c` | text | `0x4449c` | `0x43cb8` | `0x43cac` |
| `0x43f78` | text | `0x44798` | `0x43fb4` | `0x43fa8` |
| `0x547f0` | wrap | `0x55334` | `0x547b0` | `0x54b88` |
| `0x54ef4` | wrap | `0x55a38` | `0x54eb4` | `0x5528c` |
| `0x552c4` | wrap | `0x55e08` | `0x55284` | `0x5565c` |
| `0x55ef4` | wrap | `0x56a7c` | `0x55eb4` | `0x562d0` |
| `0x59ac4` | wrap | `0x5a8c0` | `0x59a84` | `0x5a2c8` |
| `0x61270` | wrap | `0x621c4` | `0x611d4` | `0x61cec` |
| `0x6d234` | wrap | `0x6e188` | `0x6d198` | `0x6dcb0` |
| `0x6e1f4` | text | `0x6f148` | `0x6e158` | `0x6ec70` |
| `0x77124` | wrap | `0x780e8` | `0x77088` | `0x77c10` |
| `0x7718c` | wrap | `0x78148` (ambiguous) | `0x770e8` (ambiguous) | `0x77c70` (ambiguous) |
| `0x7f438` | wrap | none (none) | `0x7f330` (approx.) | none (none) |
| `0x81294` | wrap | `0x822c8` | `0x81168` | `0x81dac` |
| `0xb11fc` | text | `0xb2688` (approx.) | `0xb10bc` | `0xb131c` (approx.) |
| `0xb9a00` | data | `0xbb5e8` | `0xb98f8` | `0xbb0a8` |
| `0xb9d00` | data | `0xbb8e8` | `0xb9bf8` | `0xbb0d8` |
| `0xc3548` | data | `0xc5170` | `0xc3438` | `0xc4968` |
| `0xc4648` | data | `0xc6270` | `0xc4538` | `0xc5a68` |
| `0xc8b30` | data | `0xca72c` | `0xc89f0` | `0xc9f2c` |
| `0xcab7c` | data | `0xcc774` | `0xcaa3c` | `0xcbf74` |
| `0x130e5c` | data | `0x132a64` | `0x130d1c` | `0x132224` |
| `0x130e5d` | data | `0x132a65` | `0x130d1d` | `0x132225` |
| `0x130e62` | data | `0x132a6a` | `0x130d22` | `0x13222a` |
| `0x130ec8` | data | `0x132ad0` | `0x130d88` | `0x132290` |
| `0x134960` | data | `0x136568` | `0x134820` | `0x135d28` |
| `0x1349a4` | data | `0x1365ac` | `0x134864` | `0x135d6c` |
| `0x138e00` | data | `0x13aa08` | `0x138cc0` | `0x13a1c8` |

## 3. Formats, save, names

TPA containers (`INSDIR/DATA.TPA`, `INSDIR/STREAMI.TPA`, `INSDIR/STREAMS.TPA`, `USRDIR/STREAMV.TPA`; the plan said `STREAMI/`, the
real path is `INSDIR/`): all four containers of all four discs have the same header (`0x0004C0DA`, entry count in the high half of
word 2, size - 12), the same 16-byte entry (name hash, size, offset, 0) and every entry starts with the sub-package magic
`0x0004C0DE`. The code never contains an entry hash as a constant (the names are hashed at run time).

| Container | entries KR / JP / US / PSN | same hash set as KR | entries byte-identical to KR (JP / US / PSN) | bytes identical to KR (JP / US / PSN) |
|---|---|---|---|---|
| DATA.TPA | 92 / 79 / 79 / 79 | the other three have 79 of KR's 92; KR has 13 more | 61 / 66 / 64 of 79 | 85.2 % / 93.3 % / 93.0 % |
| STREAMI.TPA | 526 all | yes | 508 / 526 / 526 | 96.4 % / 100 % / 100 % |
| STREAMS.TPA | 947 all | yes | 900 / 947 / 947 | 93.8 % / 100 % / 100 % |
| STREAMV.TPA | 92 all | yes | 82 / 90 / 88 of 92 | 88.0 % / 98.2 % / 95.0 % |

- JP vs US disc: 61 of 79 DATA entries identical. US disc vs PSN: 71 of 79. The 13 entries only KR has are the reason a KR disc has 92
  and the others 79; whether KR code needs them cannot be told statically (the names are not in the code).
- Disc sector (LBA) of each file differs per edition (e.g. STREAMV at 469104 on KR, 465664 JP, 465792 US/PSN; STREAMI at 155184 KR,
  431824 JP, 151872 US, 431952 PSN). `psprecomp/src/hle/iofilemgr.c` has the KR numbers fixed in `g_disc_lba[]`.
- **SD.BIN** (the HLE stores the guest's own buffer; `SavedataInitStart` in `hle_djmax.c`). The KR save is 15,320 B (0x3BD8) and the
  size constant 0x3BD8 sits in one routine per edition: byte-identical in JP, one instruction longer in both US editions (the routine
  stores 1 instead of 0 at offset +0x28 of a struct and loads 4 instead of 5 in a default value: a regional default, to check with a real
  US save). The key setup (`lui 0x8B1C ... 0x65AD`, 5 sites) and the checksum constant `0xB07F` (9 sites) exist in every edition at the
  same relative places. The song table (0x130EC8, 15000 B), the mode table and the item bitmap keep their distances (the size of the
  tables is the same in JP, US and PSN), and all 13 globals map with one shift per edition. The song table itself is filled at run
  time from DATA.TPA (it is in .bss), so song IDs cannot be compared from the executable. What this supports: **same size, same
  layout, same cipher**, so a KR `SD.BIN` is structurally loadable by the other editions. What needs a real save of that edition:
  the 13 KR-only DATA entries (items/crew?) may carry item bits with no counterpart; the US default above; the JP song order.
  Proposal for the import: copy `SD.BIN` into the target edition's `ms/PSP/SAVEDATA/<DISC_ID><>/`, after a timestamped backup,
  only if size is 15,320 B; never overwrite an existing save without that backup; `es_scores.json` keyed by song, to be mapped when the
  JP song order is known.

## 4. Anti-copy per edition

| Edition | raw-read check present | check function | what the HLE needs |
|---|---|---|---|
| KR 1.00 | yes | 0x14868 | as `docs/anti-copy.md` |
| JP 1.01 | yes (`lui 0x01F1/0x01F3` ioctl constants present) | 0x14A68, identical bytes | the same timings, the LBAs of JP, and the CRC32 of the first 512 bytes of **JP's** `DATA.TPA` (each edition's constant equals that CRC; the sector is served from the extracted file, so it matches without a table) |
| US disc 1.00 | yes | 0x14858, identical bytes | same, with US LBAs |
| US PSN 2.00 | **no**: no ioctl 0x01F100A6/0x01F30003 and no `sceIoIoctl` import; the function matches nothing | - | nothing (the check is gone) |
| kr102, us101u | not measured (no decrypted code) | | |

The per-edition state addresses (counter 0x130304, tracker 0x130158, 0x13027C, renderer state 0x123A00) are unique matches in JP,
US and PSN (the counter 0x130304 is not mapped in any edition, KR included: no `lui`-built reference, it is reached through a base register). Round 48/49 only has to make
`g_disc_lba[]` per edition (read from the ISO directory at prepare time and given to the host) and keep the HLE timings.

## 5. Updates

- `DATA.TPA` of the KR 1.02 update: 6 entries, all 6 hashes in the KR disc, size deltas +2000, +1392, 0, +336, +320, +1168.
  US 1.01 update: 5 entries, all 5 in the US disc, deltas +1376, 0, +320, +1168, 0. The US update entries are byte-identical to the
  same entries of **PSN 2.00** (5 of 5), and the US update vs KR update share 4 hashes (2 byte-identical).
- The `PBOOT.PBP` of both updates holds a new executable (the plan's finding is confirmed: `docs/update-1.02.md` says the
  executable is empty; it is not). 1.02's executable is 8 KB bigger than the 1.00 one. The code difference was measured in round 46b
  (section 10.2) once the executable decrypted. The update's `DATA.TPA` entries move the heap
  (`docs/update-1.02.md`), which is consistent with the code also changing.

## 6. Textures, atlas and glyphs

The pack key is a hash of the texture bytes (`render_vulkan.c`). A key is equal in two editions only when the texture bytes are
equal, which is guaranteed for every entry byte-identical in the containers above: KR vs JP 61 of 79 `DATA` entries (85 % of the bytes),
508 of 526 `STREAMI` (96 %); KR vs US/PSN 66/64 of 79 and all of `STREAMI`. That is an upper bound for the shared keys of the
non-streamed textures (an entry that differs may still hold mostly the same textures). **Not measured**: a real key count needs a
texture dump of each edition, which needs the host running on that edition (rounds 47+). The button atlas and the glyph rules
(`find_glyphs.py` texture keys) are checked the same way: they live in entries that are identical in the US editions; for JP the
entry holding them has to be checked after the first JP run.

**Measured (round 51d).** The texture dump (the 20 routes of `scripts/dump/`, avideo4 pack) was run with the host of each edition; every route reaches the
same scenes as in KR 1.00 with no variant (play routes reach gameplay, the result routes reach the result screen, lounge, menu, list). Distinct textures
and the share of KR 1.00's 276 that each edition has: kr102 283 (274 common), jp 267 (233), us100 266 (257), us200 279 (253). Union of the five: 336. A
pack made from JP only (277 textures, 176 MiB, 137 s from the dump to the BC7 files) covers 234 of us200's 279, 241 of KR 1.00's 276, 243 of kr102's 283
and 231 of us100's 266; the textures the other edition draws that the pack lacks go to the queue (9 in the two routes tried with us200).

## 7. Recommendation

1. **Architecture: a table per edition, generated by script and reviewed, plus a signature check at prepare time to refuse
   anything that does not match.** The signature search alone finds 68/74 (US) and 51/74 (JP/PSN) with no human; the rest are the
   exact places where the game changed (unlock messages, Fever list, message window), which need a person anyway. The table is
   a text file of facts (`edition -> {address: value}`) that the build turns into the `--wrap` list and the `#define`s.
   The prepare step detects the edition by `DISC_ID` + `DISC_VERSION` from `PARAM.SFO` and the SHA-256 of the decrypted module, and
   refuses an unknown one with a clear message.
2. **JP: its own code and its own data (the disc's), no mixing.** JP's DATA/STREAM contents differ from KR in 4 to 15 % of the bytes (by container);
   KR code has 13 entries JP lacks; code and data are generated per disc. Mixing "US code with JP content" is not proposed: it needs
   both discs and the study found no reason for it (US code is closer to KR than JP code is).
3. **Per-edition data folder**: `disc/`, `gen/`, `ms/`, `es_scores.json`, `es_speed.json`, the pack; the saves import is the copy
   described in section 3.
4. The two update executables need the patched `pspdecrypt` (section 10); with it they are two more editions with their own table, and the
   update is tied to its disc's `DISC_ID`.

## 8. What changes in rounds 47-50

- **47 (infrastructure)**: `game/*.c` addresses and the CMake wraps move into an edition table; detection by SFO+sha256; data folder by edition;
  `ULKS46236` out of `host.c`, `es_pipeline.py`, `es_prepare.py`, `es_main.py`, `es_gui.py`, the five locales, `IsoExtractor.kt`,
  `container.c` (allegrexrecomp) and `iofilemgr.c`; `g_disc_lba[]` from the ISO; `release_guard` knows the 3 DISC_IDs.
  First deliverable: a pspdecrypt that opens the two `PBOOT.PBP`.
- **48 (US)**: US disc table (68/74 by script; to confirm by running: wrap 0x1B40C, return addresses 0x30DF0/0x30EA4/0x319F8 and wrap 0x7F438 as approximate, 0x7718C as ambiguous), the 1-instruction
  difference of the save-defaults routine, routes per edition. PSN 2.00 needs the 7 unlock return addresses redone and the 0x163C/0x7F438
  wraps found by hand; no anti-copy work.
- **49 (JP)**: 14/18 wraps unique, 0x163C and 0x7F438 by hand, unlock code (0x413xx..0x432xx) by hand, JP song order and `es_scores.json`.
- **51 (updates and launcher; was 50)**: (decrypt problem solved in 46b, section 10) recompile the update executables (done, section 14), apply `DATA.TPA` (the KR 1.02 study of
  `docs/update-1.02.md` is wrong about the empty executable), edition picker (PC, Android, `recomplauncher.json` with a `dumps` entry
  per disc).

## 9. Not measured

- (Round 46b measured the update executables: section 10.) Still open for them: a run, the CRC/LBA of the update path, a real save.
- Nothing was compiled with the kit or run: a runtime check of the "approximate" and "review" addresses is for rounds 47-49.
- Real saves of other editions (the SD.BIN section is from code and file formats only).
- Texture keys, button atlas and glyph rules per edition (static upper bound only).
- The `STREAM*` TPA sub-package contents (encrypted by the game's cipher): equality is by SHA-1 of the whole entry.

## 10. The PBOOT updates (round 46b)

Both `PBOOT.PBP` hold the update executable in `DATA.PSP` (encrypt type 0x19, tag `0x2E5E10F0`). The firmware decrypts it as type 5
with key id 0x48 plus a 16-byte seed XORed into the key. The `pspdecrypt` pinned in the kit (`c156627`) has the tag and the key but
**not that seed**, which current PPSSPP (`Core/ELF/PrxDecrypter.cpp`, "Game PSN Update") has. With the seed added (a patch of two
lines: one constant and the `5, seed` fields of the tag's table entry) both decrypt with no other key, without `DATA.PSAR` (16 bytes)
and without an install ID: `pspdecrypt -P PBOOT.PBP` reports type 5. `s1_extract.py` uses the binary named by `ES_PSPDECRYPT`
(default: the kit's), so the study of the updates is `ES_PSPDECRYPT=<patched> python3 s1_extract.py kr102 us101u` and then
`s2_recomp.py`, `s3_match.py`, `s4_tpa.py`, `s5_save.py`, `s6_anticopy.py`, `s9_updiff.py`, `s10_updwhat.py`, `s11_updtpa.py`.

`PARAM.SFO` of each `PBOOT.PBP`: `DISC_ID` ULKS46236 (KR) / ULUS10538 (US), `APP_VER` 01.02 / 01.01, `CATEGORY` PG, `PBOOT_TITLE`
"... Patch". `DISC_ID` is what ties each update to one disc and `APP_VER` is the update version.

### 10.1 Recompiling and the host addresses

Both recompile with the unchanged `allegrexrecomp` (KR 1.02: 5632 functions, 90 C files; US 1.01: 5642, 91; all syntax-checked, VFPU
traps 0.04 %; the new text is 6.1 KB (KR) / 6.1 KB (US) bigger than the disc's). Host addresses (same method as section 2):

| Edition | wraps (18) | code addresses | data addresses | struct offsets | unique | ambiguous | approximate | review | none |
|---|---|---|---|---|---|---|---|---|---|
| KR 1.02 (PBOOT) | 14/18 | 11/29 | 13/13 | 14/14 | 52 | 1 | 13 | 7 | 1 |
| US 1.01 (PBOOT) | 14/18 | 11/29 | 13/13 | 14/14 | 52 | 1 | 13 | 7 | 1 |

Functions (KR 1.00 to KR 1.02; the US columns below are US 1.00 to US 1.01): see 10.2. The two updates behave like JP and PSN, not like the
discs: the 15 code addresses in the unlock messages (0x413A8..0x4326C), the Fever list (0x25184..0x255F0), 0x210D4 and the wraps
0x1B40C, 0x7718C, 0x7F438 move to approximate/ambiguous. 0x163C has no counterpart in either (as in JP and PSN). Data addresses
all map (the globals move by +0x17A8..+0x1808 in KR 1.02 and +0x1628..+0x1688 in US 1.01, not by one shift per edition, so the table
is per address). The save routine (size 0x3BD8, XOR key 0x8B1C65AD) of KR 1.02 has **identical bytes** to KR 1.00; US 1.01's has the
same one-instruction difference as the US disc, so the SD.BIN conclusions of section 3 stand for both. The anti-copy function is a unique
match with identical bytes (KR 1.02 at 0x1496C, US 1.01 at 0x1495C) and the CRC32 constant is the same as the disc's
(KR 0xB70C3A6D, US 0xBD089600; each equals the CRC of the first 512 bytes of the disc's `DATA.TPA`, which the update overlay keeps).
So the anti-copy needs nothing new for the updates; the LBAs are the disc's.

### 10.2 Code diff (function level, masked bytes; counts)

| Pair | functions A / B | identical | changed | A without counterpart | B new | text A -> B |
|---|---|---|---|---|---|---|
| KR 1.00 -> KR 1.02 | 3249 / 3265 | 2913 | 221 | 115 | 351 | 832,828 -> 838,972 B |
| US 1.00 -> US 1.01 | 3249 / 3268 | 2921 | 220 | 108 | 347 | 832,508 -> 838,588 B |
| KR 1.02 -> US 1.01 | 3265 / 3268 | 3088 | 171 | 6 | 232 | |
| US 1.01 -> US PSN 2.00 | 3268 / 3267 | 3001 | 225 | 42 | 266 | |
| KR 1.02 -> JP 1.01 | 3265 / 3268 | 2986 | 226 | 53 | 282 | |
| (for scale) KR 1.00 -> US 1.00 | 3249 / 3249 | 3072 | 169 | 8 | 224 | |

("new" and "without counterpart" are inflated by functions the matcher could not pair; "identical" is exact.)

- **The two updates are the same code**, apart from the regional differences between KR and US (KR 1.02 vs US 1.01 differs like KR 1.00 vs
  US 1.00 does: 171 vs 169 changed routines). **US 1.01 and PSN 2.00 do not have the same code**, only the same `DATA.TPA` entries:
  PSN 2.00 differs from US 1.01 in 225 routines, more than the region does. The update code is an intermediate build.
- **The ~8 KB**: the update brings **178 functions (51,180 bytes in 51 clusters of the .text) that exist, byte for byte, in both updates and in neither 1.00
  disc**; most are small (median 88 B, the biggest 6,268 B at 0x39B7C in KR 1.02), and the rest of the growth is the text of changed routines (net
  +1.4 KB KR, +0.6 KB US) offset by routines that disappeared. The module grows 8.1 / 8.0 KB, of which 6.1 KB is .text.
  153 of these 178 functions are also byte-identical in JP 1.01 and 159 in PSN 2.00: **the update backports the code of the JP/PSN generation to the KR/US discs**.
- Where it lands in the host's 74 addresses: exactly the 15 text addresses listed above (unlock messages 0x413A8..0x4326C, Fever list
  0x25184..0x255F0, 0x210D4), which are also the approximate/review addresses of JP and PSN. Other host wraps and offsets are unchanged.

### 10.3 The update's `DATA.TPA` (counts and sizes)

KR 1.02: 6 entries replacing disc entries 0, 1, 2, 51, 52, 65 (deltas +2000, +1392, 0, +336, +320, +1168; item counts 26, 26, 26, 25, 25, 42 -> 26, 26, 26, 25, 25, **43**).
US 1.01: 5 entries replacing disc entries 0, 1, 46, 54, 55 (deltas +1376, 0, +320, +1168, 0; items 26, 26, 25, 42, 61 -> 26, 26, 25, **43**, 61).

- The only change in item count is the 42 -> 43-item entry (the same in both: +1168 B), and that entry is byte-identical to the one in **JP 1.01 and PSN 2.00**
  (so the update adds to the KR/US disc the item the later editions have). All five US 1.01 entries are byte-identical to PSN 2.00's; KR 1.02's #2 too.
  Two KR entries (#1 +1392 B, #4 +320 B) exist only in the KR container. The entries that do not change in size (18,284 B; the 61-item one)
  differ in content, so they are corrections.
- What the entries contain (songs, unlock data, images) **is not known**: they are sub-packages encrypted by the game's cipher. What the data
  says (new item, equal to the later editions') and what the code says (unlock messages and the Fever list are the code that changed) fit
  "later build's unlock/Fever behaviour plus one more item", but the content is not read. No music count is derivable.

### 10.4 Applying an update (what the prepare step has to do)

The update's `DISC_ID` (from the `PBOOT.PBP`'s `PARAM.SFO`) has to equal the prepared disc's: KR 1.02 only on ULKS46236 and US 1.01 only on a ULUS10538
**disc** (the PSN 2.00 edition already has these entries). Prepare = the update module (relocated, recompiled) in an edition of its own; its `DATA.TPA` is **not** overlaid by the host: the new
code opens it itself (section 14). Everything else (STREAM*.TPA, system files) comes from the disc. Each is a different edition (its own table,
section 10.1), so the update executable has a table of its own, not the disc's. Done in round 51, section 14.

### 10.5 How the kit gets the `pspdecrypt` patch (proposal; nothing changed in the kit)

`pspdecrypt` is GPL-3.0 and the kit builds the pinned revision from source in `release.yml` (and ships that source tarball). The change is
two lines (one constant, one table field). Options:

1. **Patch at build time (recommended now).** Keep the `.patch` in the repo (`packaging/pspdecrypt-pboot.patch`, applied in both pspdecrypt steps of
   `release.yml` right after `git checkout "$PSPDECRYPT_REV"` with `git apply`), and put the same `.patch` next to `pspdecrypt-source-<rev>.tar.gz`
   in the release (or build the tarball from the patched tree), so the corresponding source of the shipped binary is complete. The pin stays
   `c156627`. The build fails loudly if the patch no longer applies. The two-line patch carries a key seed that is public (PPSSPP and uOFW).
2. **Upstream PR to `John-K/pspdecrypt`** with the two lines, then bump `PSPDECRYPT_REV`. Removes the patch; depends on the maintainer.
3. Do both: patch now, drop it when upstream merges.

Not recommended: a different decryptor in the launcher, or shipping a binary built elsewhere (the source offer would not match). The launcher's
call does not change: it splits `DATA.PSP` out of the `PBOOT.PBP` and runs the same program on it, as `s1_extract.py` does. A test for the patch needs
no game data: `pspdecrypt` on a file with the tag but wrong bytes must fail with the SHA-1 message and not the "Decryption failed for tag" one.


## 11. Edition infrastructure (round 47, V1)

What changed so the host can be built for one edition and the launcher can tell editions apart. Only `kr100` has a table; behaviour is unchanged.

- **Table:** `game/editions/<key>.h`, one file per edition (`kr100`, `kr102`, `jp`, `us100`, `us101`, `us200`), the same names in each. `ES_FN_*` are the
  18 wrapped functions (bare hex digits: the build and the code both read them), `ES_*` globals, `ES_RA_*`/`ES_CALL_*` code addresses, `ES_O_*` struct
  offsets, `ES_PATH_*` the `poke_resolve` paths. The 74 addresses of section 2 are all there, plus the offsets the old list skipped for being one hex digit
  (`scene+0xC`, `chart+0xC`) and the scene word. `game/edition.h` includes the table chosen by `-DES_EDITION_HEADER` and defines `ES_WRAP(ES_FN_X)` and
  `ES_REAL(ES_FN_X)`. CMake (`-DES_EDITION=<key>`, default `kr100`) reads the `ES_FN_` lines for `-Wl,--wrap=psp_func_<addr>`; a table with none is refused.
  Rounds 48 and 49 fill the other files from section 2 (and 10.1) and review them. `scripts/edition_study/hostaddrs.py` reads the pre-47 sources
  (`git show bc11950:game/...`); after round 47 the table is the list.
- **Detection:** `launcher/es_edition.py`. Key = (`DISC_ID`, `DISC_VERSION`, `APP_VER`) of the `PARAM.SFO` (discs and `PBOOT.PBP` updates), then the sha256 of the
  module `pspdecrypt` writes must match. The hashes identify a build (like the `DISC_ID`); they are not game content. Known: `kr100` (ULKS46236 1.08/01.00),
  `kr102` (ULKS46236 1.01/01.02, the update), `jp` (ULJM05836 1.01/01.00), `us100` (ULUS10538 1.01/01.00), `us101` (ULUS10538 1.00/01.01, the update),
  `us200` (ULUS10538 2.00/02.00, PSN). Unknown: "not a version the launcher knows"; known but not `kr100`: "not supported yet". `--force` still bypasses the checks.
- **Folders:** `kr100` is the data folder itself (the player's files do not move); other editions use `<data>/editions/<key>/` with the same layout
  (`disc`, `module`, `gen`, `game`, `ms`, `es_scores.json`, `es_speed.json`, pack). `es_edition.edition_dir`, `--edition <key>` in the launcher CLI and in the host
  (`<data>/editions/<key>`); the host also refuses a key other than the one it was built for. Not migrated: nothing moves. The GUI and the Android app
  stay on `kr100` until round 50 (selector).
- **pspdecrypt:** `packaging/pspdecrypt-pboot-seed.patch` (relative to the repository root of `John-K/pspdecrypt`, `git apply`), applied in `release.yml`
  (Linux, Windows) and `scripts/android_build_deps.sh`, and attached to the release next to the source archive: option 1 of 10.5.
  `pspdecrypt -P PBOOT.PBP` then decrypts both updates (type 5); the KR 1.00 module is byte for byte the same as before.

## 12. US disc 1.00 (`us100`) and US PSN 2.00 (`us200`) (round 48, V2)

Both editions are supported: the launcher prepares them, the host is built for them, and the routes of `check_scripts.sh` run on them.

### 12.1 The tables

`game/editions/us100.h` and `us200.h` are written by `scripts/edition_study/s12_table.py` from `kr100.h` and the signature match of
section 2 (`~/es-v0/match.json`), then reviewed by hand. Each line keeps the KR name; a line that is not a unique identical-bytes match
carries a note saying how it was confirmed. What the review found:

- **Return addresses (`ES_RA_*`)** that the match called similar or bracketed: the `jal` two words before each one calls the edition's
  counterpart of the same wrapped function (`ES_FN_LANE_DOWN`, `ES_FN_LIST_INPUT`, `ES_FN_GET_SCORE`, ...), checked on all 25 addresses
  of both editions with the disassembly (`llvm-objdump --triple=mipsel` on the relocated ELFs), and the sites keep KR's order. The 6
  Fever scroll-back sites and 2 speed-up sites are in the same order as KR.
- `ES_RA_ITEM_MSG_C` is KR's own value, which is 4 bytes past the real return address of its `jal` (the call at `0x43260` returns at
  `0x43268`; the table says `0x4326C`). The US and PSN values keep the same +4 so the three editions behave alike. If it is a typo, the
  row items of the result screen are not skipped in any edition (to be checked in a later round; KR is not touched here).
- **`us100`**: 68 addresses are unique matches. `ES_FN_SOUND_START_B` is `0x770F0`, not the match's `0x770E8`: it only traces and both are
  2-instruction stubs; the stub at the same distance from the thunk that calls the sound start (and with the same call site) is the one.
  `ES_FN_PACK_LOAD` (`0x7F330`) is matched by its callees; the disassembly has the same loop (loads at `+0x48`, deque erase, pack remove),
  95 instructions. The `0x12B0`/`0x12B4` conflict is a KR routine (`0x69D84`) that does not exist here; the 20 lane users keep the offsets.
- **`us200`** (code lineage of the JP build, section 2): `ES_FN_MESSAGE` is `0x1680`: the function takes a sixth argument (`t1 & 0xFF`)
  and is otherwise the KR window opener; its 13 call sites follow the KR ones in order and the 8 return addresses of the table are among them.
  `ES_FN_PACK_LOAD` is `0x7E1A8` (found by the callers of the pack remove `0x6EC70`; 95 instructions, same loop as the US disc's) and
  `ES_CALL_DEQUE_ERASE` `0xB131C` is the callee of its erase call. `ES_FN_SOUND_START_B` is `0x77C78` (the stub with the call site that
  corresponds to KR `0x1FB14`). The UMD format-string range is 0..0 (there is no anti-copy check; the trace filter stays off).
- Offsets (`ES_O_*`) are the same in all three, as the match said; `scene+0xC` and `chart+0xC` (not in the 74) and `judge+0x564` (the
  Fever object, 51 users in each build) were checked by counting the same load/store forms.
- `ES_SCENE_WORD` (`0x0805E874`) is only a fallback label: the scene word is read through the pointer at `ES_APP_PTR` and the `scene`
  poll of the host prints that label. It is not measured in these editions (the heap layout may differ); nothing depends on it.

### 12.2 The confirm button

KR confirms with circle; **both US builds confirm with cross** (a route that presses circle at the title only advances with the swap on;
the other way round it stays on the title). `ES_NATIVE_CONFIRM_CROSS` (0, 1, 1) says so; `djmax_set_confirm_cross` takes the player's wish
and swaps circle and cross on the pad value when it differs from the edition's; the exit dialog's confirm and cancel are the game's own
(after the swap). The default `auto` (locale) still means "cross confirms unless the system is Japanese or Korean": in the US builds that is no
swap. The prompts the game draws (O / X sprites) are the edition's own art.
**Button style (Xbox, Steam Deck, Switch):** the glyph rules are per edition now (round 48b; `game/editions/<key>_glyphs.inc`, see `docs/buttons.md`).
The round 48 reading did not hold: the US atlases are KR layouts under other keys, and
the "Yes / No" footer is the same texture as KR's (`0fba947c8ba1f2b9`), repainted by the same two rows. All 10 disc atlases and the pills were found
in `us100` and `us200`; in the PSN build the speed pill (`02abb1336968ad36`) reads L / R instead of LB / RB.

### 12.3 Disc layout (anti-copy)

The prepare steps write `<edition folder>/disc_lba.txt` and psprecomp reads it; see `docs/anti-copy.md` ("LBAs per edition").

### 12.4 Preparing and running

`python3 launcher/es_dev.py --iso <disc> --data <folder> --edition us100|us200` (and the launcher CLI with `--edition`) prepare
`<folder>/editions/<key>/` (disc, module, `disc_lba.txt`, `build/` with the game). The preparer refuses a disc that is another edition
than the one asked (`err.edition_mismatch`) and checks the sha256 of the decrypted module even with `--force`. The kit manifest lists
the wraps of every filled table (`editions`), `es_build.build_game(edition=...)` compiles the host with that table, and
`scripts/android_build_deps.sh --edition` does the same for Android. Run: `EmotionalSense-P3-game --data <folder> --edition us100`.
Save: the game keeps its save in `ms/PSP/SAVEDATA/ULUS10538<>/SD.BIN`; the KR save copied to that folder is accepted by both builds
(unlocks, speed and scores work).

### 12.5 Routes

`ES_CHECK_EDITION=us100 ES_CHECK_DATA=<folder> scripts/check_scripts.sh` (the build es_dev.py leaves in the edition folder is the default
game). The KR addresses of the routes (pokes and polls of the `.data/.bss` words) are moved with the table (`da`), the data folders are made
with the edition layout, and the poll label of the scene stays `0x0805E874`. The results are in the round report (`DEVOLUTIVA.md`).
Variants: `rt` in `check_scripts.sh` takes `scripts/<route>_<edition>.script` when it exists. `speed_play_32t_us200.script` is the only one:
in the PSN build the KR route's five presses of the mode list land on 6T (the song then has 7 steps instead of 5), and two presses reach
3.2T (captured: the three-lane highlight). Why the list differs from the KR / US disc one was not isolated beyond that;
the other styles use the KR route (3 presses = 4.2T) unchanged. The button-style capture check runs in the US builds too (round 48b)
(section 12.2). `speed in px/s` is the same unstable check as in KR.

Capture comparison on KR (the 8 comparison routes of round 47 with the round 48 host): identical md5 for all captures and `es_scores.json`,
except 3 captures of `mode_42t` (frames 1400, 2000, 2300) in the run made while other work was using the machine; run alone, twice, they
are identical to round 47. Timing under load can move those frames (the route's menu animation is time-driven).

## 13. Japan disc 1.01 (`jp`) (round 49, V3)

`jp` (ULJM05836, DISC_VERSION 1.01, APP_VER 01.00) is supported: the launcher prepares it, the host is built for it, the routes of
`check_scripts.sh` run on it and the button styles repaint its menus.

### 13.1 The table

`game/editions/jp.h` is written by `scripts/edition_study/s13_jp.py`: it takes every address of `us200.h` (the PSN build, same code lineage
as JP, section 2) and maps it to the JP executable with the signature match of `s3_match.py` run with **us200 as the reference** instead of
KR. Against the PSN the match is nearly complete, where against KR it left 13 approximate and 7 for review:

- Functions (us200 to JP): 2221 unique, 114 by callees, 494 in link order, 196 similar, 79 bracketed, 133 without a match. Of the 18
  wraps, 14 are unique, 2 are told apart by callees (`ES_FN_PLAY_MARK`, `ES_FN_GET_SCORE`), 1 is `ES_FN_JUDGE_INIT` (similar 1.0: only the
  relocated immediates differ) and 1 is `ES_FN_SOUND_START_B` (by hand, below). Of the 29 code addresses, 26 are unique and 3 similar
  (`ES_RA_LIST_L` and `_R`: 0.987; `ES_RA_SCORE_PANEL`: loose words identical); **26 of the 27 return addresses keep the call context**
  (the `jal` two words before calls the JP counterpart of the same wrapped function, in the KR order); the 27th is `ES_RA_ITEM_MSG_C`,
  KR's +4 value (below).
- The data addresses (11 matched, the two UMD format-string bounds by hand) move together by **+0x840 from the PSN build, +0x1C08 from KR** (one shift, as measured in section 2); each is a unique vote of its references
  (`ES_STYLE_BYTE` 54 of 64, the rest stray; `ES_MODE_TABLE` by the shift of 78 nearby references).
- Offsets (`ES_O_*`) are the same as in KR (match, section 2), and the poke paths use the JP scene pointer (`0xCA72C`).
- By hand: `ES_FN_SOUND_START_B` is `0x78150`, the jal target of the call site that corresponds to PSN `0x1F738` (the match's order pick,
  `0x78148`, is the neighbouring stub; the function only traces). `ES_FN_MESSAGE` is the PSN function with the sixth argument (unique
  match). `ES_UMD_FMT_LO/HI` (`0xBB5E8`..`0xBB8E8`) is the KR block of the check's format strings (0xB9A00..0xB9D00) found in JP by its
  first string; the span is the same `0x300`.
- `ES_RA_ITEM_MSG_C` keeps the +4 of the KR value in every edition (section 12.1).
- `ES_SCENE_WORD` (`0x0805E874`) is the fallback label of the host's `scene` poll, as in the US editions; the routes poll that word and
  reach gameplay, so the label is right here too.

### 13.2 What runs

- Anti-copy: present (the check function is the KR's bytes); `disc_lba.txt` carries the JP disc's four LBAs (DATA.TPA 54496, STREAMI.TPA
  431824, STREAMS.TPA 151744, STREAMV.TPA 465664), written by the prepare steps like in section 12.3.
  Measured (`EMOTIONALSENSE_TRACE_UMD=1`, route `gameplay_fast`, scratch copy): `umd: check vblank=423 fmt=bb744 a2=60 a3=60 a4=60 a5=35`
  without `disc_lba.txt` and `a2=61 a3=61 a4=61 a5=35` with it (the three are the durations of the check's ioctls in ms, thresholds 20/30/50;
  the check passes in both); `fmt=bb744` is inside `ES_UMD_FMT_LO..HI` (`0xBB5E8..0xBB8E8`), so the trace filter of the table is right.
- Confirm button: **circle**, like KR (`ES_NATIVE_CONFIRM_CROSS 0`): a route that presses circle at the title advances with no swap.
- Save: `ms/PSP/SAVEDATA/ULJM05836<>/SD.BIN`; the KR save copied there is accepted (unlocks, speed and scores work).
- Routes: every KR route runs unchanged (no `*_jp.script` variant was needed: the mode list and the cursor positions are KR's).

## 14. The updates as editions: Korea 1.02 (`kr102`) and USA 1.01 (`us101`) (round 51, V4a)

`kr102` (ULKS46236, DISC_VERSION 1.01, APP_VER 01.02) and `us101` (ULUS10538, DISC_VERSION 1.00, APP_VER 01.01) are supported. Use and
files: `docs/update-1.02.md`. The update runs on its base edition's disc (`kr102` on `kr100`'s, `us101` on `us100`'s).

### 14.1 The tables

`game/editions/kr102.h` and `us101.h` are written by `scripts/edition_study/s13_table.py` (the generalisation of `s13_jp.py`):
every address of a reference table is mapped to the update's executable by the signature match of `s3_match.py`. **The reference is `us200.h`**
(the PSN build): the two updates are of the PSN/JP code generation (section 10.2), and the match against it is much better than against the
disc they update.

| Reference | Edition | unique | context | similar | order | none |
|---|---|---|---|---|---|---|
| `us200.h` | `kr102` (58 addresses) | 49 (incl. 1 shifted data table) | 2 | 5 | 1 | 0 |
| `us200.h` | `us101` (58) | 49 (incl. 1 shifted) | 2 | 5 | 1 | 0 |
| `kr100.h` | `kr102` | 34 (33 + 1 shifted) | 2 (+1 by callees) | 16 + 3 bracket | 1 | 1 |
| `us100.h` | `us101` | 35 (34 + 1 shifted) | 2 | 16 + 3 bracket | 1 | 1 |

Per kind (both editions are the same): the 18 wraps are 14 unique, 2 by callees (`ES_FN_PLAY_MARK`, `ES_FN_GET_SCORE`), 1 similar 1.0
(`ES_FN_JUDGE_INIT`: only the relocated immediates differ) and 1 by link order (`ES_FN_SOUND_START_B`, below); the 29 code addresses are 25
unique and 4 similar (`ES_CALL_DEQUE_ERASE` 0.936 and the three that keep the call context: `ES_RA_LIST_L/R`, `ES_RA_SCORE_PANEL`); the 11
data addresses are 10 unique and 1 by shift (`ES_MODE_TABLE`, 78 of 78 nearby references). By hand: `ES_FN_SOUND_START_B` (`0x7825C` in `kr102`,
`0x78148` in `us101`), the `jal` target of the call site that corresponds to PSN `0x1F738`: the match's order pick is the first of the three stubs
(traces only). Offsets (`ES_O_*`) and the poke paths are copied from `us200.h` (the scene pointer moves: `0xCA330` / `0xCA1B0`).
`ES_UMD_FMT_LO/HI` are 0 as in the PSN table (the trace filter stays off).

Glyph rules: `kr102` uses `kr100_glyphs.inc` and `us101` uses `us100_glyphs.inc`. This is an **assumption** (the update's executable and
its 6 / 5 replaced entries could in principle change a texture key); no texture dump of the update editions was made in this round. The
button-style capture check of `check_scripts.sh` is the test (section 14.4).

### 14.2 Boot: the hypothesis of the plan, measured

The plan's hypothesis was that the update's code opens its `DATA.TPA` by a relative path under the `PBOOT.PBP`'s directory (the PPSSPP
boots `DATA.PSP` with that directory current and the `PBOOT.PBP` as `argv[0]`). Measured: **it opens it by an absolute path it builds itself**
(`ms0:/PSP/GAME/%s/DATA.TPA`, `%s` = the `DISC_ID`; the string is in both update modules and in `us200`'s, not in `kr100`'s), and it needs no
current directory and no `argv[0]`. `PSPRECOMP_TRACE_IO=1`, `--frames 900 --renderer null`, a copy of the data (the first io lines; the ID is
`ULKS46236` in `kr102`, `ULUS10538` in `us101`):

    io: open disc0:/PSP_GAME/INSDIR/DATA.TPA  -> <base>/disc/...       read 12, read 1472 (the disc's table, 92 entries)
    io: open disc0:/PSP_GAME/INSDIR/STREAMS.TPA, USRDIR/STREAMV.TPA, INSDIR/STREAMI.TPA   (the base's disc)
    io: open ms0:/PSP/GAME/<ID>/DATA.TPA -> <edition>/ms/PSP/GAME/<ID>/DATA.TPA   read 12, read 96 (kr102: 6 entries; us101: read 80: 5 entries)
    io: read fd 7 at <offset of an updated entry> ...   (the updated entries are read from the update's file; 3 reads of 18284 B and one of 163916 B in kr102)
    io: open ms0:/PSP/GAME/<ID>/DATA.TPA   (again, later: read 12, read 96)

So the update's own `DATA.TPA` is read for the entries it replaces and the disc's for the rest, by the new code: no overlay, no `DATA.combined.TPA`,
no mix. `game/update_overlay.c` and `host.c:618-622` are gone. Only `psp_io_set_disc_root` was added (`psprecomp`): `disc0:` lives in
the base edition's folder (`ES_DISC_EDITION` in the table), with that folder's `disc_lba.txt`. The raw-sector anti-copy check works on it
(section 4; the update modules have the check, the routes reach gameplay).

### 14.3 The save

The update uses its own folder `ms/PSP/SAVEDATA/<ID><>/SD.BIN`. The base edition's `SD.BIN` is accepted (a copy made by the first preparation, with a
backup of the base's; see `docs/update-1.02.md`): the routes that read the save (unlock, speed, scores) run on it.

### 14.4 Routes (`scripts/check_scripts.sh`)

`ES_CHECK_EDITION=kr102|us101 ES_CHECK_DATA=<folder prepared by es_main.py --update>`: the game is `<folder>/editions/<key>/game/`
and the scratch copy links the base edition's disc as well. Round 51: 45 OK, 0 FAIL in each of kr100, kr102, us100, us101, us200 and jp.
`kr102` has the newer mode list (as `us200`): 3.2T is two presses down, so the speed route in 3.2T has a variant,
`scripts/speed_play_32t_kr102.script`; `us101` keeps the disc's list and needs none.

## 15. Picker and updates in the windows (round 51b, V4b)

**PC (Tk).** `es_main.prepared_editions` lists what is built, `preparable_updates` the updates whose base is prepared, `last_edition` is
the one played last (`edition` in `launcher.json`) or KR 1.00. The play screen builds its rows from that (`Ui.play_items`): the picker row
only with two or more editions, "Prepare an update..." only when an update has its base. The setup screen's second row (round 54) is the update chosen *after* the image: disabled until a valid image of `kr100`/`us100`
(for `jp` and `us200` the screen says the edition has no update), refused when the PBOOT is another edition's, and "Continue" then prepares
the base and the update in that order on one progress bar (`Ui.prepare_stages`). Android does the same (`pendingUpdate`, one `PrepareJob`). A preparation runs with
`PrepareOptions(edition, root, update_src)` like the CLI; when it ends, the new edition becomes current and `copy_base_save`
copies the base's save and records once (backup in `<base>/save-backups/`), no question. That copy-by-default is the CLI's; the offer
is a message, not a dialog.
The window prepares the edition of the chosen image (`Ui.iso_edition`), not only KR 1.00. Tested by `PickerLogic` (the Tk window itself was not opened).

**CLI and RecompLauncher.** `--prepare --iso <image>` without `--edition` reads the image's `PARAM.SFO` (`es_prepare.disc_edition`).
`recomplauncher.json` has one `dumps` entry per disc and the setting `edition`. Its `done` marker is now `{data}/es_prepared.json`, written by `--prepare`
for any edition (round 51c; `prepared.json` stays KR 1.00's). The decrypted PSN dump is not in `dumps`: its CRC is the player's own and the schema has no entry
without one. An update has no input in the schema (optional inputs are unknown to us), so it stays a launcher/CLI step.

**AI texture pack (round 51d).** One pack in the data root serves every edition (`docs/technical.md`, "One pack for every edition"); the dump runs with the
game of the edition the player has, so a player with only the JP, US or PSN disc can make it. No route needed an edition variant; the US editions confirm with
cross, and the routes' circle press works there through the confirm swap (`EMOTIONALSENSE_CONFIRM=circle` makes the guest see its own confirm button).

**Android (round 51c).** Done by construction, not by one more screen:
- *Kit.* `android_build_deps.sh` builds the host for the six editions (`--edition <key>` for one). `game/*.c` that include `edition.h` (found with `-MMD`: buttons, exit_dialog, guest_patches, hfps, hle_djmax, host, score, speed) are compiled once per edition into `objs/<key>/`, the other nine once into `objs/`; `kit_manifest.json` (format 3) has `editions.<key>.{wrap,host_objs}`. The on-device link takes the entry of the edition being prepared.
- *Edition.* `Edition.kt` is `es_edition.py` (keys, SFO triples, module sha256, `base`, the known LBAs); `IsoExtractor` accepts the three DISC_IDs, tells the edition by the SFO and extracts to `Edition.dir` (kr100: `filesDir`, others `filesDir/editions/<key>`), `RecompPipeline` checks the decrypted module's sha256 (never skipped) and links the edition's objects. An update's executable is the `DATA.PSP` of its `PBOOT.PBP`.
- *Update.* `UpdateInstaller`: the folder picked (SAF tree, depth 6, in a folder named like a disc id) gives `PBOOT.PBP` and `DATA.TPA`; the SFO says the update, the base disc must be extracted, `DATA.TPA` header and entry hashes are checked against the base's; the two files go to `<edition>/ms/PSP/GAME/<DISC_ID>/`; the base's save and `es_scores.json` are copied once with a backup. Only a folder is accepted (a single `PBOOT.PBP` document has no reachable sibling `DATA.TPA` through SAF).
- *Running.* One module package holds a library per prepared edition (`Edition.soName`), so an install never drops another edition; `ModuleState` has one state per edition (kr100 keeps `filesDir/module_state.json`); `GameActivity` takes `edition`, loads that library and passes `--edition` (the host resolves `editions/<key>` and the base's disc itself). The launcher shows "Edition" with two or more prepared and opens the last one.
- *Not done:* the app has no locale files (its texts are Portuguese in the code), so the edition names are there too; nothing was run on a device.


## Preparing another disc (round 55)

On the PC launcher (round 57: the play screen is Play, Edition, Options, "Disc and save...", Quit; the rest is on the "Disc and save..." screen), "Prepare another disc..." is always there once something is prepared. It opens the setup screen (disc,
optional update, Continue) with a back (button, Esc, circle) that returns to the play screen unchanged; a disc already prepared can be prepared
again. The edition just prepared becomes the current one, and with two or more editions the "Edition: X" row switches between them.

## Wraps that the generated code bypasses (round 57)

`--wrap=psp_func_<addr>` redirects only the references an object file does not define. When the file `djmax_funcs_NNN.c` that defines a wrapped
function also calls it, that call goes to the real function and the host wrapper never runs. Counted in the generated code of each edition
(calls in the defining file / in other files), for the `ES_FN_` entries that have any call in their own file:

| Edition | Function | In its own file | In other files |
|---|---|---|---|
| `kr100`, `us100` | `SOUND_START_A` | 1 | 1 |
| `jp` | `LIST_DRAW`, `LIST_BADGE` | 7, 6 | 0, 0 (never runs) |
| `jp` | `SOUND_START_A`, `AES_BLOCK`, `JUDGE_INIT` | 1, 1, 2 | 1, 1, 2 |
| `us101` | `LIST_DRAW`, `LIST_BADGE` | 7, 6 | 0, 0 (never runs) |
| `us101` | `SOUND_START_A`, `AES_BLOCK`, `JUDGE_INIT` | 1, 2, 2 | 1, 0, 2 |
| `us200`, `kr102` | `PACK_LOAD`, `PLAY_MARK`, `SOUND_START_A` | 1, 1, 1 | 0, 5, 1 |

**Fixed in round 58.** The recompiler now takes the wrapped addresses (`emit ... --extern <addr>`, from each table's `ES_FN_` lines) and emits every
one alone in `djmax_ext_<ADDR>.c`, so no call is in its defining file and every call goes through the wrap (`scripts/check_wraps.py`: 0 in all
six editions; the other units are identical to the old ones minus the moved bodies). What the newly reached hooks do and what was measured: see
the round 58 report. The list's overlay (round 57) still marks the list as drawn from the tick: the draw wraps now run, but they are called only 1 to 3 times on entering the list, so the tick stays as the safer mark. The speed overlay's
geometry is `ES_UI_*` in each table; all six measured the same.
