// Whackz.cpp - GreasyCratez Whackz: 4x4 Arcade Mole-Whacking Game Instrument for Akai MPC
//
// SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez
//
// Signal & UI flow:
//   MPC Pads (MIDI Note On) -> Pad Map (Scale/Chrom/C1/C2) -> 4x4 Mole Engine ->
//     1. Stereo Arcade SFX Synth (mallet bonks, rising combo chimes, golden fanfare, jingles)
//     2. Throttled audio-thread parameter reports (<= 8 per block, ~15 Hz, quiet 2 s after load)
//        driving 16 FilmStrip mole holes + glowing red 7-segment LED score/time/hi-score digits.

#include "mpc_plugin.h"
#include "gc_preset_report.h"
#include "WhackzEngine.h"

#include <atomic>
#include <cmath>
#include <cstdio>

class Whackz : public mpc::Plugin {
public:
    enum ParamIndex : int {
        kVolume = 0,       // Param 0: Master Volume (harmless when nudged on load)
        kScreen,           // 0=Menu, 1=Play, 2=Scores, 3=Options, 4=GameOver
        kDifficulty,       // 0=Easy, 1=Normal, 2=Turbo
        kRoundTime,        // 0=30s, 1=45s, 2=60s
        kPadMap,           // 0=Scale, 1=Chrom, 2=C1 (36), 3=C2 (48)
        kAudioMode,        // 0=Full, 1=SFX Only, 2=Mute
        kResetScores,      // Bool: tap to clear high scores

        kHole0,            // 7..22: 16 mole holes (pad 0=bottom-left .. pad 15=top-right)
        kHoleLast = kHole0 + whackz::kNumHoles - 1,

        kScoreD2,          // 23: Score hundreds LED (0..9, 10=blank)
        kScoreD1,          // 24: Score tens LED
        kScoreD0,          // 25: Score ones LED
        kTimeD1,           // 26: Time tens LED
        kTimeD0,           // 27: Time ones LED
        kBestD2,           // 28: Top Hi-Score hundreds LED
        kBestD1,           // 29: Top Hi-Score tens LED
        kBestD0,           // 30: Top Hi-Score ones LED
        kLevel,            // 31: Speed Level 1..9
        kNewBest,          // 32: Bool: New High Score badge on Game Over
        kLastPad,          // 33: Last pad hit (0=none, 1..16)

        kHi1,              // 34..38: Top 5 High Scores (saved in state)
        kHi2,
        kHi3,
        kHi4,
        kHi5,

        kHi1D2,            // 39..53: 3 LED digits x 5 high-score rows
        kHi1D1,
        kHi1D0,
        kHi2D2,
        kHi2D1,
        kHi2D0,
        kHi3D2,
        kHi3D1,
        kHi3D0,
        kHi4D2,
        kHi4D1,
        kHi4D0,
        kHi5D2,
        kHi5D1,
        kHi5D0,

        kNumParams
    };

    static mpc::PluginInfo makeInfo() {
        mpc::PluginInfo info;
        info.name         = "Whackz Game";
        info.vendor       = "GreasyCratez";
        info.uniqueId     = MPC_FOURCC('W','h','k','z');
        info.version      = 1020; // 0.1.2 = X*10000 + Y*1000 + Z*10
        info.isInstrument = true;
        info.numInputs    = 0;
        info.numOutputs   = 2;
        info.wantsMidi    = true;
        info.sendsMidi    = false;
        info.tailSamples  = 22050;
        return info;
    }

    Whackz() : mpc::Plugin(makeInfo()) {
        addParam(mpc::floatParam("volume", "Volume", 0.0f, 100.0f, 80.0f, "%", 0));
        addParam(mpc::choiceParam("screen", "Screen", {"Menu", "Play", "Scores", "Options", "GameOver"}, 0));
        addParam(mpc::choiceParam("difficulty", "Difficulty", {"Easy", "Normal", "Turbo"}, 1));
        addParam(mpc::choiceParam("round_time", "Round Time", {"30s", "45s", "60s"}, 1));
        addParam(mpc::choiceParam("pad_map", "Pad Map", {"Scale", "Chrom", "C1 (36)", "C2 (48)"}, 0));
        addParam(mpc::choiceParam("sfx_mode", "Audio Mode", {"Full", "SFX Only", "Mute"}, 0));
        addParam(mpc::boolParam("reset_scores", "Reset Scores", false));

        for (int i = 0; i < whackz::kNumHoles; ++i) {
            char id[16], name[16];
            std::snprintf(id, sizeof(id), "hole_%d", i);
            std::snprintf(name, sizeof(name), "Hole %d", i + 1);
            addParam(mpc::intParam(id, name, 0, 7, 0));
        }

        addParam(mpc::intParam("score_d2", "Score 100s", 0, 10, 10));
        addParam(mpc::intParam("score_d1", "Score 10s",  0, 10, 10));
        addParam(mpc::intParam("score_d0", "Score 1s",   0, 10, 0));
        addParam(mpc::intParam("time_d1",  "Time 10s",   0, 10, 4));
        addParam(mpc::intParam("time_d0",  "Time 1s",    0, 10, 5));
        addParam(mpc::intParam("best_d2",  "Best 100s",  0, 10, 10));
        addParam(mpc::intParam("best_d1",  "Best 10s",   0, 10, 10));
        addParam(mpc::intParam("best_d0",  "Best 1s",    0, 10, 0));
        addParam(mpc::intParam("level",    "Level",      1, 9,  1));
        addParam(mpc::boolParam("new_best", "New Best",  false));
        addParam(mpc::intParam("last_pad", "Last Pad",   0, 16, 0));

        for (int r = 0; r < whackz::kNumHighScores; ++r) {
            char id[16], name[16];
            std::snprintf(id, sizeof(id), "hi_%d", r + 1);
            std::snprintf(name, sizeof(name), "Rank %d", r + 1);
            addParam(mpc::intParam(id, name, 0, 999, 0));
        }
        for (int r = 0; r < whackz::kNumHighScores; ++r) {
            char id2[16], id1[16], id0[16];
            char n2[16],  n1[16],  n0[16];
            std::snprintf(id2, sizeof(id2), "hi%d_d2", r + 1);
            std::snprintf(id1, sizeof(id1), "hi%d_d1", r + 1);
            std::snprintf(id0, sizeof(id0), "hi%d_d0", r + 1);
            std::snprintf(n2,  sizeof(n2),  "R%d 100s", r + 1);
            std::snprintf(n1,  sizeof(n1),  "R%d 10s",  r + 1);
            std::snprintf(n0,  sizeof(n0),  "R%d 1s",   r + 1);
            addParam(mpc::intParam(id2, n2, 0, 10, 10));
            addParam(mpc::intParam(id1, n1, 0, 10, 10));
            addParam(mpc::intParam(id0, n0, 0, 10, 0));
        }

        // Built-in programs (presets) for quick difficulty/mode picks
        auto makeProg = [this](float vol, int diff, int rtime, int padMap, int audio) {
            std::vector<float> v((size_t)numParams(), 0.0f);
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            v[kVolume] = vol;
            v[kDifficulty] = (float)diff;
            v[kRoundTime] = (float)rtime;
            v[kPadMap] = (float)padMap;
            v[kAudioMode] = (float)audio;
            return v;
        };
        addProgram("Arcade Normal",   makeProg(80.0f, 1, 1, 0, 0));
        addProgram("Easy Warmup",     makeProg(80.0f, 0, 1, 0, 0));
        addProgram("Turbo Frenzy",    makeProg(85.0f, 2, 0, 0, 0));
        addProgram("Marathon 60s",    makeProg(80.0f, 1, 2, 0, 0));
        addProgram("Chromatic Pads",  makeProg(80.0f, 1, 1, 1, 0));

        for (int i = 0; i < kNumParams; ++i) {
            lastSent_[i] = -999;
            dirty_[i] = false;
        }
        engine_.prepare(44100.0);
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override {
        sr_ = sampleRate > 1000.0 ? sampleRate : 44100.0;
        preparePending_.store(true, std::memory_order_release);
    }

    void reset() override {
        resetPending_.store(true, std::memory_order_release);
    }

    void parameterChanged(int index, float plainValue) override {
        if (suppressParamEcho_) return;
        if (index == kScreen) {
            int sc = static_cast<int>(std::lround(plainValue));
            // Ignore echo of our own automated screen change
            if (sc != lastSent_[kScreen]) {
                pendingScreen_.store(sc, std::memory_order_release);
            }
        } else if (index == kResetScores) {
            if (plainValue >= 0.5f) {
                resetScoresPending_.store(true, std::memory_order_release);
            }
        }
    }

    void process(mpc::ProcessContext& ctx) override {
        if (preparePending_.exchange(false, std::memory_order_acq_rel)) {
            engine_.prepare(ctx.sampleRate > 1000.0 ? ctx.sampleRate : sr_);
        }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) {
            // Load persisted high scores from parameters into engine without overwriting
            // restored parameter values (so VST state round-trips bit-identically).
            int hs[whackz::kNumHighScores];
            for (int r = 0; r < whackz::kNumHighScores; ++r) {
                hs[r] = getInt(kHi1 + r);
            }
            engine_.resetAll();
            engine_.setHighScores(hs);
            // Sync lastSent_ shadows to current parameter values so we don't spuriously
            // notify or overwrite restored state until the game is actually interacted with.
            for (int i = 0; i < kNumParams; ++i) {
                lastSent_[i] = getInt(i);
                dirty_[i] = false;
            }
            // Clear any button triggers that arrived during effSetChunk / project load
            resetScoresPending_.store(false, std::memory_order_release);
            pendingScreen_.store(-1, std::memory_order_release);
            uiNeedsSync_ = false;
            // Quiet for 2 s after open / reset / state load (house rule)
            quietSamples_ = static_cast<int>(ctx.sampleRate * 2.0);
            uiTickSamples_ = 0;
        }

        // Handle user-requested high score reset
        if (resetScoresPending_.exchange(false, std::memory_order_acq_rel)) {
            engine_.resetHighScores();
            writeDisplayParam(kResetScores, 0, true);
            uiNeedsSync_ = true;
            uiTickSamples_ = 0;
        }

        const int difficulty = getInt(kDifficulty);
        const int roundTime  = getInt(kRoundTime);
        const int padMap     = getInt(kPadMap);
        const int audioMode  = getInt(kAudioMode);
        const float masterGain = get(kVolume) * 0.01f;

        // Handle user-triggered screen switch (Menu / Play / Scores / Options)
        int reqScreen = pendingScreen_.exchange(-1, std::memory_order_acq_rel);
        if (reqScreen >= 0 && reqScreen <= whackz::kScreenGameOver) {
            if (reqScreen == whackz::kScreenPlay && !engine_.isPlaying()) {
                engine_.startGame(difficulty, roundTime, audioMode);
                // User actively pressed Play -> host is live, start UI updates immediately
                quietSamples_ = 0;
                uiTickSamples_ = 0;
                uiNeedsSync_ = true;
            } else if (reqScreen != whackz::kScreenPlay) {
                engine_.stopGame(reqScreen);
                quietSamples_ = 0;
                uiTickSamples_ = 0;
                uiNeedsSync_ = true;
            }
        }

        // Process incoming MIDI pad hits
        bool anyPadHit = false;
        for (int i = 0; i < ctx.numMidiEvents; ++i) {
            const mpc::MidiEvent& ev = ctx.midi[i];
            if (ev.isNoteOn()) {
                engine_.onMidiNoteOn(ev.note(), padMap, audioMode);
                anyPadHit = true;
            }
        }

        // Advance game simulation & render arcade audio
        if (ctx.numOutputs >= 2 && ctx.outputs[0] && ctx.outputs[1]) {
            engine_.processBlock(ctx.outputs[0], ctx.outputs[1], ctx.numFrames, masterGain, audioMode);
        }

        // Quiet period after load/reset
        if (quietSamples_ > 0) {
            quietSamples_ -= ctx.numFrames;
            if (quietSamples_ < 0) quietSamples_ = 0;
            return;
        }

        // Only sync display parameters when the game is active or user interacted
        if (engine_.isPlaying() || anyPadHit || uiNeedsSync_) {
            uiTickSamples_ -= ctx.numFrames;
            if (uiTickSamples_ <= 0) {
                uiTickSamples_ = static_cast<int>(ctx.sampleRate / 15.0);
                syncStateToParams(true);
                if (!engine_.isPlaying()) uiNeedsSync_ = false;
            }
        }

        flushDirtyNotifications(8);
    }

private:
    static void split3Digits(int val, int& d2, int& d1, int& d0) {
        val = std::max(0, std::min(999, val));
        int h = val / 100;
        int t = (val / 10) % 10;
        int o = val % 10;
        d2 = (h > 0) ? h : 10;                  // 10 = blank leading zero
        d1 = (h > 0 || t > 0) ? t : 10;
        d0 = o;
    }

    static void split2Digits(int val, int& d1, int& d0) {
        val = std::max(0, std::min(99, val));
        d1 = val / 10;
        d0 = val % 10;
    }

    void writeDisplayParam(int idx, int val, bool markDirty) {
        if (idx < 0 || idx >= kNumParams) return;
        if (lastSent_[idx] == val) return;
        lastSent_[idx] = val;
        suppressParamEcho_ = true;
        set(idx, static_cast<float>(val));
        suppressParamEcho_ = false;
        if (markDirty) dirty_[idx] = true;
    }

    void syncStateToParams(bool markDirty) {
        // Screen (e.g. automatic transition to Game Over when timer hits 0)
        writeDisplayParam(kScreen, engine_.screen(), markDirty);

        // 16 mole holes
        for (int i = 0; i < whackz::kNumHoles; ++i) {
            writeDisplayParam(kHole0 + i, engine_.holeFrame(i), markDirty);
        }

        // Score LEDs
        int sd2, sd1, sd0;
        split3Digits(engine_.score(), sd2, sd1, sd0);
        writeDisplayParam(kScoreD2, sd2, markDirty);
        writeDisplayParam(kScoreD1, sd1, markDirty);
        writeDisplayParam(kScoreD0, sd0, markDirty);

        // Timer LEDs (show selected round time when not playing)
        int showTime = engine_.isPlaying()
            ? engine_.timeSeconds()
            : (getInt(kRoundTime) == 0 ? 30 : (getInt(kRoundTime) == 2 ? 60 : 45));
        int td1, td0;
        split2Digits(showTime, td1, td0);
        writeDisplayParam(kTimeD1, td1, markDirty);
        writeDisplayParam(kTimeD0, td0, markDirty);

        // Best (Rank 1) LEDs on playfield bezel
        int topScore = std::max(engine_.highScore(0), engine_.score());
        int bd2, bd1, bd0;
        split3Digits(topScore, bd2, bd1, bd0);
        writeDisplayParam(kBestD2, bd2, markDirty);
        writeDisplayParam(kBestD1, bd1, markDirty);
        writeDisplayParam(kBestD0, bd0, markDirty);

        // Level, New Best badge, Last Pad tester
        writeDisplayParam(kLevel,   engine_.level(), markDirty);
        writeDisplayParam(kNewBest, engine_.newBest() ? 1 : 0, markDirty);
        writeDisplayParam(kLastPad, engine_.lastPad(), markDirty);

        // High Scores (Ranks 1..5 + their 15 LED digits)
        for (int r = 0; r < whackz::kNumHighScores; ++r) {
            int hs = engine_.highScore(r);
            writeDisplayParam(kHi1 + r, hs, markDirty);
            int r2, r1, r0;
            split3Digits(hs, r2, r1, r0);
            int base = kHi1D2 + r * 3;
            writeDisplayParam(base + 0, r2, markDirty);
            writeDisplayParam(base + 1, r1, markDirty);
            writeDisplayParam(base + 2, r0, markDirty);
        }
    }

    void flushDirtyNotifications(int budget) {
        int sent = 0;
        // Prioritize screen & holes first so gameplay feels instant
        for (int i = 0; i < kNumParams && sent < budget; ++i) {
            int idx = (flushCursor_ + i) % kNumParams;
            if (dirty_[idx]) {
                dirty_[idx] = false;
                notifyHostParameterChanged(idx);
                sent++;
                flushCursor_ = (idx + 1) % kNumParams;
            }
        }
    }

    double sr_ = 44100.0;
    std::atomic<bool> preparePending_{false};
    std::atomic<bool> resetPending_{true};
    std::atomic<bool> resetScoresPending_{false};
    std::atomic<int>  pendingScreen_{-1};

    int quietSamples_ = 88200;
    int uiTickSamples_ = 0;
    int flushCursor_ = 0;
    bool suppressParamEcho_ = false;
    bool uiNeedsSync_ = false;

    int  lastSent_[kNumParams];
    bool dirty_[kNumParams];

    whackz::GameEngine engine_;
};

GC_PLUGIN_ENTRY(Whackz)
