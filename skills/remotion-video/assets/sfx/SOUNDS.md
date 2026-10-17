# Recorded sound effects

Every file here is CC0 1.0 (public domain dedication): free to use, change and ship, no credit required.
Built by `tools/build_sfx.py` from the pinned downloads it lists; `sounds.json` is what music.py reads.

| Kind | File | Recording | Author | Where | Shaping |
|---|---|---|---|---|---|
| whoosh | `whoosh.ogg` | Air whoosh | pyranostudios | [source](https://opengameart.org/content/air-whoosh) | one pass cut from the loop |
| pop | `pop.ogg` | Interface Sounds / Audio/drop_003.ogg | Kenney (kenney.nl) | [source](https://kenney.nl/assets/interface-sounds) | as recorded |
| chime | `chime.ogg` | Interface Sounds / Audio/glass_001.ogg | Kenney (kenney.nl) | [source](https://kenney.nl/assets/interface-sounds) | as recorded |
| tick | `tick.ogg` | Interface Sounds / Audio/tick_002.ogg | Kenney (kenney.nl) | [source](https://kenney.nl/assets/interface-sounds) | as recorded |
| click | `click.ogg` | Interface Sounds / Audio/click_001.ogg | Kenney (kenney.nl) | [source](https://kenney.nl/assets/interface-sounds) | as recorded |
| thud | `thud.ogg` | Impact Sounds / Audio/impactSoft_heavy_000.ogg | Kenney (kenney.nl) | [source](https://kenney.nl/assets/impact-sounds) | as recorded |
| rise | `rise.ogg` | Air whoosh | pyranostudios | [source](https://opengameart.org/content/air-whoosh) | that pass reversed, cut at its loudest point and slowed to 1.4 s |

All were trimmed, faded (4 ms in, 30 ms out, less on the shortest), resampled to 48 kHz and matched in loudness to the
code-built effect they replace (by their loudest 50 ms). `hit` in sounds.json is where in the file the event lands
(the centre of its loudest 10 ms).
