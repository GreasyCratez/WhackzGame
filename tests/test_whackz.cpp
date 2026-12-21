// test_whackz.cpp - Unit tests for Whackz game engine, pad tracking, scoring,
// speed progression, high scores, and arcade SFX audio output.
//
// SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez

#include "../src/WhackzEngine.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

static int gFails = 0;

#define CHECK(cond, msg) do { \
    if (!(cond)) { \
        std::fprintf(stderr, "FAIL [%s:%d]: %s\n", __FILE__, __LINE__, (msg)); \
        gFails++; \
    } \
} while (0)

static void renderBlocks(whackz::GameEngine& eng, float seconds, int audioMode = whackz::kAudioFull,
                         float* peakOut = nullptr, bool* finiteOut = nullptr) {
    constexpr int kBlock = 128;
    constexpr double kSr = 44100.0;
    int totalFrames = static_cast<int>(seconds * kSr);
    float bufL[kBlock], bufR[kBlock];
    float peak = 0.0f;
    bool allFinite = true;

    for (int done = 0; done < totalFrames; done += kBlock) {
        int n = (totalFrames - done < kBlock) ? (totalFrames - done) : kBlock;
        for (int i = 0; i < n; ++i) { bufL[i] = 0.0f; bufR[i] = 0.0f; }
        eng.processBlock(bufL, bufR, n, 0.8f, audioMode);
        for (int i = 0; i < n; ++i) {
            if (!std::isfinite(bufL[i]) || !std::isfinite(bufR[i])) allFinite = false;
            float a = std::fabs(bufL[i]);
            float b = std::fabs(bufR[i]);
            if (a > peak) peak = a;
            if (b > peak) peak = b;
        }
    }
    if (peakOut) *peakOut = peak;
    if (finiteOut) *finiteOut = allFinite;
}

static void testPadMapping() {
    whackz::GameEngine eng;
    CHECK(eng.mapNoteToPad(36, whackz::kPadC1) == 0,  "C1 pad 1 == 0");
    CHECK(eng.mapNoteToPad(51, whackz::kPadC1) == 15, "C1 pad 16 == 15");
    CHECK(eng.mapNoteToPad(52, whackz::kPadC1) == -1, "C1 ignores note 52");

    CHECK(eng.mapNoteToPad(48, whackz::kPadC2) == 0,  "C2 pad 1 == 0");
    CHECK(eng.mapNoteToPad(63, whackz::kPadC2) == 15, "C2 pad 16 == 15");
    CHECK(eng.mapNoteToPad(36, whackz::kPadC2) == -1, "C2 ignores note 36");

    // Chromatic auto-octave across C0..C5
    const int octBases[] = {24, 36, 48, 60, 72, 84};
    for (int base : octBases) {
        whackz::GameEngine e;
        for (int p = 0; p < 16; ++p) {
            CHECK(e.mapNoteToPad(base + p, whackz::kPadChrom) == p, "Chrom pad p == p");
        }
    }

    // MPC Pad Perform C Major scale (default on new Plugin Tracks) across C1, C2, C3, C4
    const int cMajOffs[16] = {0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17, 19, 21, 23, 24, 26};
    const int cMinOffs[16] = {0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17, 19, 20, 22, 24, 26};
    for (int base : {36, 48, 60, 72}) {
        whackz::GameEngine emaj, emin;
        for (int p = 0; p < 16; ++p) {
            CHECK(emaj.mapNoteToPad(base + cMajOffs[p], whackz::kPadScale) == p, "C Major pad p == p");
            CHECK(emin.mapNoteToPad(base + cMinOffs[p], whackz::kPadScale) == p, "C Minor pad p == p");
        }
    }
}

static void testGameplayScoringAndSpeedup() {
    whackz::GameEngine eng;
    eng.prepare(44100.0);
    eng.startGame(whackz::kDiffNormal, 0 /*30s*/, whackz::kAudioFull);
    CHECK(eng.isPlaying(), "Game started");
    CHECK(eng.screen() == whackz::kScreenPlay, "Screen is Play");
    CHECK(eng.score() == 0, "Initial score is 0");
    CHECK(eng.level() == 1, "Initial level is 1");

    // Advance until a mole appears
    int foundHole = -1;
    float peak = 0.0f;
    bool finite = true;
    for (int step = 0; step < 30; ++step) {
        renderBlocks(eng, 0.1f, whackz::kAudioFull, &peak, &finite);
        CHECK(finite, "Audio finite during pop-up");
        for (int h = 0; h < whackz::kNumHoles; ++h) {
            int f = eng.holeFrame(h);
            if (f == whackz::kFramePeek || f == whackz::kFrameHalf || f == whackz::kFrameUp || f == whackz::kFrameGolden) {
                foundHole = h;
                break;
            }
        }
        if (foundHole >= 0) break;
    }
    CHECK(foundHole >= 0, "A mole popped up within 3 seconds");

    // Hit an EMPTY hole first -> miss, score stays 0
    int emptyHole = (foundHole + 1) % whackz::kNumHoles;
    for (int h = 0; h < whackz::kNumHoles; ++h) {
        if (eng.holeFrame(h) == whackz::kFrameEmpty) { emptyHole = h; break; }
    }
    eng.onMidiNoteOn(36 + emptyHole, whackz::kPadC1, whackz::kAudioFull);
    CHECK(eng.score() == 0, "Hitting empty hole does not score");
    CHECK(eng.misses() == 1, "Miss counter incremented");
    CHECK(eng.holeFrame(emptyHole) == whackz::kFrameMiss, "Empty hole shows miss puff");

    // Hit the ACTIVE mole -> score increases, hole shows WHACKED!
    eng.onMidiNoteOn(36 + foundHole, whackz::kPadC1, whackz::kAudioFull);
    CHECK(eng.score() >= 1, "Hitting active mole awards point(s)");
    CHECK(eng.hits() == 1, "Hit counter incremented");
    CHECK(eng.holeFrame(foundHole) == whackz::kFrameWhacked, "Hit mole shows WHACKED frame");

    // Render whack audio and verify it's audible and bounded
    float hitPeak = 0.0f;
    bool hitFinite = true;
    renderBlocks(eng, 0.25f, whackz::kAudioFull, &hitPeak, &hitFinite);
    CHECK(hitFinite, "Hit audio is finite");
    CHECK(hitPeak > 0.05f && hitPeak <= 1.0f, "Hit audio is audible and <= 1.0");

    // Play out the rest of the 30s round, hitting moles as they appear, and check level ramps up
    int maxLevelSeen = eng.level();
    int totalTicks = 0;
    while (eng.isPlaying() && totalTicks < 400) {
        renderBlocks(eng, 0.1f, whackz::kAudioFull, &peak, &finite);
        CHECK(finite, "Audio finite throughout round");
        if (eng.level() > maxLevelSeen) maxLevelSeen = eng.level();
        for (int h = 0; h < whackz::kNumHoles; ++h) {
            int f = eng.holeFrame(h);
            if (f == whackz::kFrameUp || f == whackz::kFrameGolden) {
                eng.onMidiNoteOn(36 + h, whackz::kPadC1, whackz::kAudioFull);
            }
        }
        totalTicks++;
    }

    CHECK(!eng.isPlaying(), "Game finished when timer hit 0");
    CHECK(eng.screen() == whackz::kScreenGameOver, "Transitioned to Game Over");
    CHECK(maxLevelSeen >= 8, "Speed level ramped up over time");
    CHECK(eng.score() >= 10, "Scored multiple moles across full round");
    CHECK(eng.highScore(0) == eng.score(), "High score #1 recorded");
    CHECK(eng.newBest(), "New Best flag raised on first high score");

    // Reset high scores
    eng.resetHighScores();
    CHECK(eng.highScore(0) == 0, "High scores reset to 0");
}

static void testMenuPadAudio() {
    whackz::GameEngine eng;
    eng.prepare(44100.0);
    eng.onMidiNoteOn(60, whackz::kPadC1, whackz::kAudioFull);
    float peak = 0.0f;
    bool finite = true;
    renderBlocks(eng, 0.15f, whackz::kAudioFull, &peak, &finite);
    CHECK(finite, "Menu pad audio finite");
    CHECK(peak > 0.05f && peak <= 1.0f, "Menu pad hit produces audible test bonk");
}

int main() {
    testPadMapping();
    testGameplayScoringAndSpeedup();
    testMenuPadAudio();
    if (gFails == 0) {
        std::printf("PASS: all Whackz engine & DSP tests passed.\n");
        return 0;
    }
    std::fprintf(stderr, "FAILED: %d check(s) failed.\n", gFails);
    return 1;
}
