# Whackz Game

![Whackz Game](docs/screenshots/whackz-game.png)

A mole-whacking arcade game for Akai MPC standalones (MPC OS 3.10.1 or later, Preferences → Enhancements (Beta) →
Enable Enhancements and External Plugin Support). It loads as an instrument: you play it on the **16 pads**. Moles pop
up out of a 4×4 field of holes on the touch screen, the pace rises as the clock runs down, and hitting the matching pad
whacks the mole. All sounds are synthesized by the plugin. It does not run on the MPC Sample.

## What is in it (0.1.2)

- **4×4 playfield:** 16 holes mapped one to one to the pads (bottom left = Pad 1, top right = Pad 16), with peeking and
  full-up moles, golden moles worth 3 points, a mallet hit, a dizzy retreat and a miss puff for an empty hole.
- **LED scoreboard:** score, time, level (L1–L9) and high score above the holes.
- **Five screens on one tab:** Main Menu (Play, High Scores, Options), Playfield (with a MENU button), High Scores
  (top five, with Reset), Options and Game Over (final score, high score, a badge for a new best).
- **Options:** Difficulty (Easy, Normal, Turbo), Round Time (30, 45 or 60 s), Audio Mode (Full, SFX, Mute), Pad Map
  (Scale, Chrom, C1, C2), a Live Pad Tester and the sound volume.
- **Sounds:** pop-up boings, mallet hits with rising combo chimes, a golden fanfare, miss thuds, countdown ticks and
  start and finish jingles. No samples.
- **Five built-in programs:** Arcade Normal, Easy Warmup, Turbo Frenzy, Marathon 60s, Chromatic Pads.

## Playing it

1. Load **Whackz Game** on a Plugin Track.
2. Open **Options**, tap Pad 1 (bottom left) and check that the **Live Pad Tester** reads `PAD 1`. If it does not, pick
   another **Pad Map**:
   - **Scale** (default): for the pads playing a seven-note scale rooted on C.
   - **Chrom**: for the pads playing chromatically from a C.
   - **C1** (notes 36–51) or **C2** (notes 48–63): fixed chromatic ranges.

   In Scale and Chrom the game works out the octave from what you play, so tap Pad 1 first.
3. Tap **PLAY GAME** and whack.

Q-Links: in Screen mode the sound volume; in Program mode Volume, Difficulty, Round Time and Pad Map on Q-Links 1–4.

The score table is part of the plugin's settings: it is saved with the project and with MPC presets. Picking one of the
built-in programs clears it.

## Install

Copy the `GreasyCratez - VST - Whackz Game` folder into a `VST2 Plugins` folder on an internal or external MPC drive,
then restart the MPC and load **Whackz Game** on a Plugin Track.

## Status

- 0.1.2: tested on an MPC Key 61 (MPC OS 3.11.0.12), see `tested.json`. Built for arm32 + arm64 (and native for the host
  simulator); game engine tests pass, host_sim PASS (19 checks), preset-report PASS, validator 0 errors, Linux sanitizer
  checks pass (engine tests; there is no end-to-end test).
- Not tried on a 64-bit (Gen2) MPC.
- MPE: no. MIDI out: no. Desktop builds: not made (standalone MPCs only).

## CPU

Very light: host_sim measures about 0.1 % of one desktop core per 128-frame block. Expect several times that on an MPC,
which is still small. Not measured separately on hardware.

## Changes

- **0.1.2**: first public release.

## Building

Put the folder in `<sdk>/plugins/` of an MPC Plugin SDK checkout (or set `MPC_SDK`)
and run `python "plugins/Whackz Game/tools/build_all.py"`. It needs Python with Pillow (the skin is drawn from code).

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT, see LICENSE. All game, sound and drawing code is original. Includes the MPC Plugin SDK framework (MIT). Fonts used
to draw the skin (`tools/fonts/`, licences beside them): Bangers, Archivo Black, Barlow Semi Condensed and Silkscreen
(SIL Open Font License 1.1).
