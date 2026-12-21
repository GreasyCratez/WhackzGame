// WhackzEngine.h - Real-time 4x4 mole-whacking game engine & retro arcade SFX synth
// for Akai MPC standalone hardware.
//
// SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez
//
// Design:
//   - Zero heap allocations, locks, or I/O in process() / tick().
//   - 16 holes mapped directly to the 4x4 MPC pad grid:
//       pad 0..3   = bottom row (left -> right)  [Pads 1..4]
//       pad 4..7   = row 2                       [Pads 5..8]
//       pad 8..11  = row 3                       [Pads 9..12]
//       pad 12..15 = top row (left -> right)     [Pads 13..16]
//   - 8 visual frames per hole (matching mole_hole.png filmstrip):
//       0 = Empty 3D hole
//       1 = Peeking (ears/helmet tip)
//       2 = Half-up
//       3 = Full-up (normal mole, +1 pt)
//       4 = Full-up (golden bonus mole, +3 pts)
//       5 = WHACKED! (mallet + POW stars)
//       6 = Dizzy retreat
//       7 = Empty-hole MISS puff
//   - Synthesized arcade audio: punchy mallet bonks, rising combo chimes,
//     golden mole fanfare, pop-up boings, miss thuds, countdown ticks, and jingles.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace whackz {

constexpr int kNumHoles      = 16;
constexpr int kNumHighScores = 5;
constexpr int kMaxSfxVoices  = 12;

enum ScreenMode : int {
    kScreenMenu     = 0,
    kScreenPlay     = 1,
    kScreenScores   = 2,
    kScreenOptions  = 3,
    kScreenGameOver = 4
};

enum Difficulty : int {
    kDiffEasy   = 0,
    kDiffNormal = 1,
    kDiffTurbo  = 2
};

enum PadMapMode : int {
    kPadScale   = 0, // MPC Pad Perform 7-note scale (C Major / Minor / Modes, any octave) -> Pads 1..16
    kPadChrom   = 1, // Chromatic 16-pad auto-octave (Pad Perform Chromatic) -> Pads 1..16
    kPadC1      = 2, // Fixed Chromatic 36..51 (MPC Drum Bank A)
    kPadC2      = 3  // Fixed Chromatic 48..63
};

enum AudioMode : int {
    kAudioFull    = 0,
    kAudioSfxOnly = 1,
    kAudioMute    = 2
};

enum HoleFrame : int {
    kFrameEmpty   = 0,
    kFramePeek    = 1,
    kFrameHalf    = 2,
    kFrameUp      = 3,
    kFrameGolden  = 4,
    kFrameWhacked = 5,
    kFrameDizzy   = 6,
    kFrameMiss    = 7
};

enum HoleState : int {
    kHoleEmpty = 0,
    kHoleRising,
    kHoleUp,
    kHoleHiding,
    kHoleWhacked,
    kHoleMissed
};

struct Hole {
    HoleState state = kHoleEmpty;
    bool golden = false;
    float timer = 0.0f;
    float dwellTime = 1.0f;
    int frame = kFrameEmpty;
};

// Lightweight polyphonic retro arcade SFX synthesizer (no allocations, <1% ARM CPU)
class ArcadeSynth {
public:
    enum Wave : int { kSine = 0, kTri, kSquare, kNoise };

    struct Voice {
        bool active = false;
        Wave wave = kSine;
        float phase = 0.0f;
        float freq = 440.0f;
        float endFreq = 440.0f;
        float age = 0.0f;
        float duration = 0.1f;
        float delay = 0.0f;
        float gain = 0.3f;
        float pan = 0.0f; // -1..1
    };

    void prepare(double sr) {
        sr_ = sr > 1000.0 ? static_cast<float>(sr) : 44100.0f;
        invSr_ = 1.0f / sr_;
        reset();
    }

    void reset() {
        for (int i = 0; i < kMaxSfxVoices; ++i) voices_[i].active = false;
        rng_ = 0x51A7C0DEu;
    }

    void spawnTone(Wave w, float f0, float f1, float dur, float gain, float delay = 0.0f, float pan = 0.0f) {
        int slot = -1;
        float oldestAge = -1.0f;
        for (int i = 0; i < kMaxSfxVoices; ++i) {
            if (!voices_[i].active) { slot = i; break; }
            if (voices_[i].age > oldestAge) { oldestAge = voices_[i].age; slot = i; }
        }
        if (slot < 0) return;
        Voice& v = voices_[slot];
        v.active = true;
        v.wave = w;
        v.phase = 0.0f;
        v.freq = f0;
        v.endFreq = f1;
        v.age = 0.0f;
        v.duration = dur > 0.005f ? dur : 0.005f;
        v.delay = delay > 0.0f ? delay : 0.0f;
        v.gain = gain;
        v.pan = pan;
    }

    // Playful pop-up boing
    void playPopUp(int pad, bool golden) {
        float pan = ((pad & 3) - 1.5f) * 0.45f;
        if (golden) {
            spawnTone(kTri, 520.0f, 1040.0f, 0.11f, 0.22f, 0.0f, pan);
            spawnTone(kSine, 780.0f, 1560.0f, 0.12f, 0.18f, 0.04f, pan);
        } else {
            spawnTone(kSine, 240.0f, 520.0f, 0.09f, 0.16f, 0.0f, pan);
        }
    }

    // Satisfying rubber mallet BONK + rising combo arcade chime
    void playHit(int pad, int streak, bool golden) {
        float pan = ((pad & 3) - 1.5f) * 0.45f;
        // Mallet low thump
        spawnTone(kSine, 195.0f, 62.0f, 0.11f, 0.46f, 0.0f, pan);
        // Crispy mallet slap noise
        spawnTone(kNoise, 900.0f, 300.0f, 0.032f, 0.24f, 0.0f, pan);
        // Rising arcade score bell
        int s = streak < 1 ? 1 : (streak > 12 ? 12 : streak);
        float base = 440.0f * std::pow(1.059463f, static_cast<float>((s - 1) * 2));
        if (golden) {
            spawnTone(kSquare, 587.33f, 587.33f, 0.08f, 0.22f, 0.00f, pan);
            spawnTone(kSquare, 880.00f, 880.00f, 0.09f, 0.22f, 0.06f, pan);
            spawnTone(kSquare, 1174.66f, 1174.66f, 0.16f, 0.24f, 0.12f, pan);
        } else {
            spawnTone(kTri, base, base * 1.5f, 0.12f, 0.26f, 0.015f, pan);
        }
    }

    // Hollow empty-hole thud
    void playMiss(int pad) {
        float pan = ((pad & 3) - 1.5f) * 0.45f;
        spawnTone(kTri, 150.0f, 75.0f, 0.10f, 0.28f, 0.0f, pan);
        spawnTone(kSquare, 110.0f, 82.0f, 0.08f, 0.12f, 0.02f, pan);
    }

    // Menu / pad test chirp
    void playPadTest(int pad) {
        float pan = ((pad & 3) - 1.5f) * 0.45f;
        float freq = 220.0f * std::pow(1.059463f, static_cast<float>(pad));
        spawnTone(kSine, 180.0f, 70.0f, 0.09f, 0.30f, 0.0f, pan);
        spawnTone(kTri, freq, freq * 1.02f, 0.13f, 0.24f, 0.0f, pan);
    }

    // Countdown last-5-seconds tick
    void playTick(bool finalSec) {
        float f = finalSec ? 1320.0f : 880.0f;
        spawnTone(kSquare, f, f, 0.055f, 0.18f, 0.0f, 0.0f);
    }

    // Arcade start jingle (C5 - E5 - G5 - C6)
    void playStartJingle() {
        spawnTone(kSquare, 523.25f, 523.25f, 0.08f, 0.20f, 0.00f, -0.2f);
        spawnTone(kSquare, 659.25f, 659.25f, 0.08f, 0.20f, 0.08f,  0.2f);
        spawnTone(kSquare, 783.99f, 783.99f, 0.08f, 0.20f, 0.16f, -0.2f);
        spawnTone(kSquare, 1046.5f, 1046.5f, 0.22f, 0.24f, 0.24f,  0.0f);
    }

    // Game Over fanfare (triumphant if new high score)
    void playGameOver(bool newBest) {
        if (newBest) {
            spawnTone(kSquare, 523.25f, 523.25f, 0.09f, 0.22f, 0.00f, -0.25f);
            spawnTone(kSquare, 659.25f, 659.25f, 0.09f, 0.22f, 0.09f,  0.25f);
            spawnTone(kSquare, 783.99f, 783.99f, 0.09f, 0.22f, 0.18f, -0.25f);
            spawnTone(kSquare, 1046.5f, 1046.5f, 0.14f, 0.24f, 0.27f,  0.0f);
            spawnTone(kTri,    1318.5f, 1318.5f, 0.30f, 0.26f, 0.42f,  0.0f);
        } else {
            spawnTone(kTri, 523.25f, 493.88f, 0.14f, 0.24f, 0.00f, 0.0f);
            spawnTone(kTri, 440.00f, 415.30f, 0.14f, 0.24f, 0.14f, 0.0f);
            spawnTone(kTri, 392.00f, 349.23f, 0.28f, 0.26f, 0.28f, 0.0f);
        }
    }

    // Render stereo audio into outL / outR
    void render(float* outL, float* outR, int numFrames, float masterGain) {
        if (masterGain <= 0.0001f) return;
        for (int n = 0; n < numFrames; ++n) {
            float sumL = 0.0f;
            float sumR = 0.0f;
            for (int i = 0; i < kMaxSfxVoices; ++i) {
                Voice& v = voices_[i];
                if (!v.active) continue;
                if (v.delay > 0.0f) {
                    v.delay -= invSr_;
                    continue;
                }
                float t = v.age / v.duration;
                if (t >= 1.0f) {
                    v.active = false;
                    continue;
                }
                float f = v.freq + (v.endFreq - v.freq) * t;
                v.phase += f * invSr_;
                if (v.phase >= 1.0f) v.phase -= 1.0f;

                float s = 0.0f;
                switch (v.wave) {
                    case kSine:
                        s = std::sin(v.phase * 6.2831853f);
                        break;
                    case kTri:
                        s = 4.0f * std::fabs(v.phase - 0.5f) - 1.0f;
                        break;
                    case kSquare:
                        s = (v.phase < 0.5f ? 0.7f : -0.7f);
                        break;
                    case kNoise:
                        rng_ ^= rng_ << 13;
                        rng_ ^= rng_ >> 17;
                        rng_ ^= rng_ << 5;
                        s = (static_cast<float>(rng_ & 0xFFFFu) / 32768.0f) - 1.0f;
                        break;
                }

                // Fast attack, smooth exponential-like decay
                float env = (t < 0.04f) ? (t / 0.04f) : ((1.0f - t) * (1.0f - t));
                float out = s * env * v.gain;
                float gL = 0.707f * (1.0f - v.pan * 0.5f);
                float gR = 0.707f * (1.0f + v.pan * 0.5f);
                sumL += out * gL;
                sumR += out * gR;
                v.age += invSr_;
            }
            // Soft limiter so overlapping voices never clip
            sumL *= masterGain;
            sumR *= masterGain;
            outL[n] += std::tanh(sumL);
            outR[n] += std::tanh(sumR);
        }
    }

private:
    Voice voices_[kMaxSfxVoices];
    float sr_ = 44100.0f;
    float invSr_ = 1.0f / 44100.0f;
    uint32_t rng_ = 0x51A7C0DEu;
};

// Core mole-whacking game state machine
class GameEngine {
public:
    GameEngine() {
        resetAll();
    }

    void prepare(double sr) {
        sr_ = sr > 1000.0 ? sr : 44100.0;
        synth_.prepare(sr_);
    }

    void resetAll() {
        screen_ = kScreenMenu;
        playing_ = false;
        score_ = 0;
        streak_ = 0;
        maxStreak_ = 0;
        hits_ = 0;
        misses_ = 0;
        level_ = 1;
        newBest_ = false;
        lastPad_ = 0;
        autoBase_ = -1;
        scaleBase_ = -1;
        timeRemaining_ = 45.0f;
        roundDuration_ = 45.0f;
        lastWholeSec_ = 45;
        spawnCooldown_ = 0.5f;
        clearHoles();
        synth_.reset();
    }

    void clearHoles() {
        for (int i = 0; i < kNumHoles; ++i) {
            holes_[i] = Hole{};
        }
    }

    void setHighScores(const int scores[kNumHighScores]) {
        for (int i = 0; i < kNumHighScores; ++i) {
            highScores_[i] = std::max(0, std::min(999, scores[i]));
        }
        sortHighScores();
    }

    void resetHighScores() {
        for (int i = 0; i < kNumHighScores; ++i) highScores_[i] = 0;
        scoresDirty_ = true;
    }

    void startGame(int difficulty, int roundTimeChoice, int audioMode) {
        difficulty_ = std::max(0, std::min(2, difficulty));
        roundDuration_ = (roundTimeChoice == 0) ? 30.0f : (roundTimeChoice == 2 ? 60.0f : 45.0f);
        timeRemaining_ = roundDuration_;
        lastWholeSec_ = static_cast<int>(std::ceil(timeRemaining_));
        score_ = 0;
        streak_ = 0;
        maxStreak_ = 0;
        hits_ = 0;
        misses_ = 0;
        level_ = 1;
        newBest_ = false;
        playing_ = true;
        screen_ = kScreenPlay;
        clearHoles();
        spawnCooldown_ = 0.45f; // first mole pops up almost immediately!
        if (audioMode == kAudioFull) {
            synth_.playStartJingle();
        }
    }

    void stopGame(int targetScreen) {
        playing_ = false;
        screen_ = targetScreen;
        clearHoles();
    }

    // Map incoming MIDI note to pad index 0..15, or -1 if outside active pad map.
    // - kPadScale (default): matches MPC Plugin Track's default Pad Perform (C Major / Minor / 7-note scales)
    //   across any octave, mapping all 16 pads (2 octaves + 2nd) 1-to-1 to Holes 1..16!
    // - kPadChrom: auto-octave chromatic 16-pad window [autoBase_ .. autoBase_+15].
    int mapNoteToPad(int midiNote, int padMapMode) {
        if (midiNote < 0 || midiNote > 127) return -1;
        switch (padMapMode) {
            case kPadScale: {
                // 27-semitone lookup for any 7-note diatonic scale rooted on C:
                // C=0, Db/D=1, Eb/E=2, F/F#=3, G=4, Ab/A=5, Bb/B=6, C+1=7, ..., C+2=14, Db/D+2=15
                static constexpr int kScalePad[27] = {
                    0, 1, 1, 2, 2, 3, 3, 4, 5, 5, 6, 6,
                    7, 8, 8, 9, 9, 10, 10, 11, 12, 12, 13, 13,
                    14, 15, 15
                };
                if (scaleBase_ < 0 || midiNote < scaleBase_ || midiNote > scaleBase_ + 26) {
                    int octC = (midiNote / 12) * 12;
                    if (octC > 96) octC = 96;
                    scaleBase_ = octC;
                }
                int off = midiNote - scaleBase_;
                if (off < 0) off = 0;
                if (off > 26) off = 26;
                return kScalePad[off];
            }
            case kPadChrom:
                if (autoBase_ < 0 || midiNote < autoBase_ || midiNote >= autoBase_ + 16) {
                    int octC = (midiNote / 12) * 12;
                    if (octC > 112) octC = 112;
                    autoBase_ = octC;
                }
                return midiNote - autoBase_;
            case kPadC1:
                return (midiNote >= 36 && midiNote < 52) ? (midiNote - 36) : -1;
            case kPadC2:
            default:
                return (midiNote >= 48 && midiNote < 64) ? (midiNote - 48) : -1;
        }
    }

    // Handle a pad hit (MIDI note-on)
    void onMidiNoteOn(int midiNote, int padMapMode, int audioMode) {
        // Stir PRNG with player timing/notes so every game is unique
        rng_ ^= static_cast<uint32_t>(midiNote * 2654435761u) + totalSamples_;

        int pad = mapNoteToPad(midiNote, padMapMode);
        if (pad < 0) {
            // In non-play screens, still give audio feedback for any note (good for host_sim & pad testing)
            if (!playing_ && audioMode != kAudioMute) {
                synth_.playPadTest(midiNote & 15);
            }
            return;
        }

        lastPad_ = pad + 1; // 1..16 for UI tester

        if (!playing_) {
            if (audioMode != kAudioMute) {
                synth_.playPadTest(pad);
            }
            return;
        }

        Hole& h = holes_[pad];
        bool hittable = (h.state == kHoleRising || h.state == kHoleUp || h.state == kHoleHiding);
        if (hittable) {
            bool isGolden = h.golden;
            int pts = isGolden ? 3 : 1;
            score_ = std::min(999, score_ + pts);
            hits_++;
            streak_++;
            if (streak_ > maxStreak_) maxStreak_ = streak_;

            h.state = kHoleWhacked;
            h.timer = 0.0f;
            h.frame = kFrameWhacked;
            if (audioMode != kAudioMute) {
                synth_.playHit(pad, streak_, isGolden);
            }
        } else if (h.state == kHoleEmpty || h.state == kHoleMissed) {
            // Whacked an empty hole
            misses_++;
            streak_ = 0;
            h.state = kHoleMissed;
            h.timer = 0.0f;
            h.frame = kFrameMiss;
            if (audioMode != kAudioMute) {
                synth_.playMiss(pad);
            }
        }
    }

    // Advance game simulation by numFrames samples and render arcade audio
    void processBlock(float* outL, float* outR, int numFrames, float masterGain, int audioMode) {
        totalSamples_ += static_cast<uint32_t>(numFrames);
        float dt = static_cast<float>(numFrames) / static_cast<float>(sr_);

        if (playing_) {
            updateGameplay(dt, audioMode);
        }

        float gain = (audioMode == kAudioMute) ? 0.0f : masterGain;
        synth_.render(outL, outR, numFrames, gain);
    }

    // Accessors for UI sync & tests
    int screen() const { return screen_; }
    bool isPlaying() const { return playing_; }
    int score() const { return score_; }
    int timeSeconds() const { return std::max(0, std::min(99, static_cast<int>(std::ceil(timeRemaining_)))); }
    int level() const { return level_; }
    bool newBest() const { return newBest_; }
    int lastPad() const { return lastPad_; }
    int holeFrame(int i) const { return (i >= 0 && i < kNumHoles) ? holes_[i].frame : 0; }
    int highScore(int rank) const { return (rank >= 0 && rank < kNumHighScores) ? highScores_[rank] : 0; }
    int hits() const { return hits_; }
    int misses() const { return misses_; }
    int maxStreak() const { return maxStreak_; }
    bool consumeScoresDirty() { bool d = scoresDirty_; scoresDirty_ = false; return d; }

private:
    uint32_t nextRng() {
        rng_ ^= rng_ << 13;
        rng_ ^= rng_ >> 17;
        rng_ ^= rng_ << 5;
        return rng_;
    }

    float nextFloat() {
        return static_cast<float>(nextRng() & 0xFFFFFFu) / 16777216.0f;
    }

    void sortHighScores() {
        std::sort(highScores_, highScores_ + kNumHighScores, [](int a, int b) { return a > b; });
    }

    void recordFinalScore() {
        if (score_ <= 0) {
            newBest_ = false;
            return;
        }
        int prevTop = highScores_[0];
        if (score_ > highScores_[kNumHighScores - 1]) {
            highScores_[kNumHighScores - 1] = score_;
            sortHighScores();
            scoresDirty_ = true;
            newBest_ = (score_ > prevTop);
        } else {
            newBest_ = false;
        }
    }

    void updateGameplay(float dt, int audioMode) {
        timeRemaining_ -= dt;
        int wholeSec = timeSeconds();
        if (wholeSec < lastWholeSec_) {
            lastWholeSec_ = wholeSec;
            if (wholeSec >= 1 && wholeSec <= 5 && audioMode != kAudioMute) {
                synth_.playTick(wholeSec == 1);
            }
        }

        if (timeRemaining_ <= 0.0f) {
            timeRemaining_ = 0.0f;
            playing_ = false;
            screen_ = kScreenGameOver;
            clearHoles();
            recordFinalScore();
            if (audioMode == kAudioFull) {
                synth_.playGameOver(newBest_);
            } else if (audioMode == kAudioSfxOnly) {
                synth_.playTick(true);
            }
            return;
        }

        // Progress 0.0 -> 1.0 as time runs down: ramps speed & level 1..9!
        float progress = 1.0f - (timeRemaining_ / (roundDuration_ > 1.0f ? roundDuration_ : 45.0f));
        progress = std::max(0.0f, std::min(1.0f, progress));
        level_ = 1 + static_cast<int>(progress * 8.0f);
        if (level_ > 9) level_ = 9;

        // Difficulty tuning (Easy / Normal / Turbo)
        float diffSpeed = (difficulty_ == kDiffEasy) ? 0.78f : (difficulty_ == kDiffTurbo ? 1.32f : 1.0f);
        float spawnInterval = (0.98f - 0.66f * progress) / diffSpeed; // speeds up over time!
        if (spawnInterval < 0.20f) spawnInterval = 0.20f;

        float dwellBase = (1.65f - 0.92f * progress) / diffSpeed;
        if (dwellBase < 0.48f) dwellBase = 0.48f;

        int maxActive = 1 + static_cast<int>(progress * 2.5f) + (difficulty_ == kDiffTurbo ? 1 : 0);
        if (maxActive > 4) maxActive = 4;

        // Update all 16 holes
        int activeMoles = 0;
        for (int i = 0; i < kNumHoles; ++i) {
            Hole& h = holes_[i];
            if (h.state == kHoleEmpty) continue;
            h.timer += dt;

            switch (h.state) {
                case kHoleRising:
                    if (h.timer < 0.065f) {
                        h.frame = kFramePeek;
                    } else if (h.timer < 0.13f) {
                        h.frame = kFrameHalf;
                    } else {
                        h.state = kHoleUp;
                        h.timer = 0.0f;
                        h.frame = h.golden ? kFrameGolden : kFrameUp;
                    }
                    activeMoles++;
                    break;

                case kHoleUp:
                    h.frame = h.golden ? kFrameGolden : kFrameUp;
                    if (h.timer >= h.dwellTime) {
                        h.state = kHoleHiding;
                        h.timer = 0.0f;
                        h.frame = kFrameHalf;
                    }
                    activeMoles++;
                    break;

                case kHoleHiding:
                    if (h.timer < 0.065f) {
                        h.frame = kFrameHalf;
                    } else if (h.timer < 0.13f) {
                        h.frame = kFramePeek;
                    } else {
                        h.state = kHoleEmpty;
                        h.timer = 0.0f;
                        h.frame = kFrameEmpty;
                        streak_ = 0; // escaped mole breaks combo
                    }
                    activeMoles++;
                    break;

                case kHoleWhacked:
                    if (h.timer < 0.22f) {
                        h.frame = kFrameWhacked;
                    } else if (h.timer < 0.40f) {
                        h.frame = kFrameDizzy;
                    } else {
                        h.state = kHoleEmpty;
                        h.timer = 0.0f;
                        h.frame = kFrameEmpty;
                    }
                    break;

                case kHoleMissed:
                    if (h.timer < 0.18f) {
                        h.frame = kFrameMiss;
                    } else {
                        h.state = kHoleEmpty;
                        h.timer = 0.0f;
                        h.frame = kFrameEmpty;
                    }
                    break;

                default:
                    break;
            }
        }

        // Spawn new mole when cooldown expires
        spawnCooldown_ -= dt;
        if (spawnCooldown_ <= 0.0f && activeMoles < maxActive) {
            int emptyList[kNumHoles];
            int emptyCount = 0;
            for (int i = 0; i < kNumHoles; ++i) {
                if (holes_[i].state == kHoleEmpty) emptyList[emptyCount++] = i;
            }
            if (emptyCount > 0) {
                int pick = emptyList[nextRng() % static_cast<uint32_t>(emptyCount)];
                Hole& h = holes_[pick];
                h.state = kHoleRising;
                h.timer = 0.0f;
                h.golden = (level_ >= 2 && nextFloat() < 0.13f);
                float jitter = 0.85f + 0.30f * nextFloat();
                h.dwellTime = dwellBase * (h.golden ? 0.82f : 1.0f) * jitter;
                h.frame = kFramePeek;

                if (audioMode != kAudioMute) {
                    synth_.playPopUp(pick, h.golden);
                }
            }
            spawnCooldown_ = spawnInterval * (0.78f + 0.44f * nextFloat());
        }
    }

    double sr_ = 44100.0;
    uint32_t totalSamples_ = 0;
    uint32_t rng_ = 0xCAFEBABEu;

    int screen_ = kScreenMenu;
    bool playing_ = false;
    int difficulty_ = kDiffNormal;
    float roundDuration_ = 45.0f;
    float timeRemaining_ = 45.0f;
    int lastWholeSec_ = 45;
    float spawnCooldown_ = 0.5f;

    int score_ = 0;
    int streak_ = 0;
    int maxStreak_ = 0;
    int hits_ = 0;
    int misses_ = 0;
    int level_ = 1;
    bool newBest_ = false;
    int lastPad_ = 0;
    int autoBase_ = -1;  // uncalibrated chromatic base
    int scaleBase_ = -1; // uncalibrated Pad Perform scale base

    int highScores_[kNumHighScores] = {0, 0, 0, 0, 0};
    bool scoresDirty_ = false;

    Hole holes_[kNumHoles];
    ArcadeSynth synth_;
};

} // namespace whackz
