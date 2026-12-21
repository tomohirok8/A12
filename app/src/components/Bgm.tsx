"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/**
 * オリジナルのチップチューン BGM。
 * 既存作品の曲は使わず、Web Audio API でその場で音を合成してループ再生します。
 * ブラウザの自動再生制限があるため、再生はユーザーの操作(ボタン)で始めます。
 */

// 音名 → 周波数(Hz)。A4 = 440Hz を基準にした平均律。
const SEMITONE: Record<string, number> = {
  C: 0, "C#": 1, D: 2, "D#": 3, E: 4, F: 5, "F#": 6, G: 7, "G#": 8, A: 9, "A#": 10, B: 11,
};
function freq(note: string): number {
  const m = /^([A-G]#?)(\d)$/.exec(note);
  if (!m) return 0;
  const midi = SEMITONE[m[1]] + (Number(m[2]) + 1) * 12; // C-1 = midi 0
  return 440 * Math.pow(2, (midi - 69) / 12);
}

type Note = [string | null, number]; // [音名(休符は null), 長さ(8分音符いくつ分)]

// 明るく勇ましい、オリジナルの「ぼうけん」メロディ(ハ長調ベース、16小節ループ)。
const LEAD: Note[] = [
  ["E5", 2], ["G5", 2], ["A5", 2], ["G5", 1], ["E5", 1],
  ["D5", 2], ["C5", 2], ["E5", 3], [null, 1],
  ["F5", 2], ["E5", 2], ["D5", 2], ["C5", 1], ["D5", 1],
  ["E5", 2], ["G5", 2], ["C5", 3], [null, 1],
  ["A4", 2], ["C5", 2], ["E5", 2], ["D5", 1], ["C5", 1],
  ["B4", 2], ["D5", 2], ["G5", 3], [null, 1],
  ["A5", 2], ["G5", 2], ["F5", 2], ["E5", 1], ["D5", 1],
  ["E5", 3], ["C5", 1], ["C5", 3], [null, 1],
];

// ベース(各小節の根音を刻む)。
const BASS: Note[] = [
  ["C3", 2], ["G3", 2], ["C3", 2], ["G3", 2],
  ["F3", 2], ["C3", 2], ["G3", 2], ["G3", 2],
  ["F3", 2], ["C3", 2], ["F3", 2], ["C3", 2],
  ["A2", 2], ["E3", 2], ["G3", 2], ["G3", 2],
  ["F3", 2], ["C3", 2], ["A2", 2], ["E3", 2],
  ["G3", 2], ["D3", 2], ["G3", 2], ["G3", 2],
  ["F3", 2], ["C3", 2], ["F3", 2], ["G3", 2],
  ["C3", 2], ["G3", 2], ["C3", 4],
];

const STEP = 0.15; // 8分音符1つ分の秒数(≒ テンポ100)

interface Voice {
  type: OscillatorType;
  notes: Note[];
  gain: number;
}
const VOICES: Voice[] = [
  { type: "square", notes: LEAD, gain: 0.16 },
  { type: "triangle", notes: BASS, gain: 0.22 },
];

function loopLength(notes: Note[]): number {
  return notes.reduce((n, [, d]) => n + d, 0);
}

export function Bgm() {
  const [on, setOn] = useState(false);
  const [ready, setReady] = useState(false);
  const ctxRef = useRef<AudioContext | null>(null);
  const masterRef = useRef<GainNode | null>(null);
  const timerRef = useRef<number | null>(null);
  // 各声部の「次にスケジュールすべき音の、ループ内インデックスと絶対時刻」
  const cursorRef = useRef<{ idx: number; time: number }[]>([]);

  useEffect(() => {
    setReady(typeof window !== "undefined" && (!!window.AudioContext || !!(window as any).webkitAudioContext));
    try {
      if (localStorage.getItem("a12-bgm") === "on") setOn(true);
    } catch {}
  }, []);

  const playNote = useCallback((ctx: AudioContext, master: GainNode, type: OscillatorType, f: number, start: number, dur: number, g: number) => {
    if (f <= 0) return;
    const osc = ctx.createOscillator();
    const env = ctx.createGain();
    osc.type = type;
    osc.frequency.value = f;
    // 短いアタック & リリースで「ピコピコ」感を出す
    env.gain.setValueAtTime(0.0001, start);
    env.gain.exponentialRampToValueAtTime(g, start + 0.01);
    env.gain.exponentialRampToValueAtTime(0.0001, start + dur * 0.9);
    osc.connect(env).connect(master);
    osc.start(start);
    osc.stop(start + dur);
  }, []);

  const stop = useCallback(() => {
    if (timerRef.current !== null) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    const ctx = ctxRef.current;
    if (ctx) {
      ctx.close().catch(() => {});
      ctxRef.current = null;
      masterRef.current = null;
    }
  }, []);

  const start = useCallback(() => {
    const Ctx = window.AudioContext || (window as any).webkitAudioContext;
    if (!Ctx) return;
    const ctx: AudioContext = new Ctx();
    const master = ctx.createGain();
    master.gain.value = 0.5;
    master.connect(ctx.destination);
    ctxRef.current = ctx;
    masterRef.current = master;

    const now = ctx.currentTime + 0.1;
    cursorRef.current = VOICES.map(() => ({ idx: 0, time: now }));

    // 先読みスケジューラ:少し先までの音を precise な時刻で予約する
    const schedule = () => {
      const c = ctxRef.current;
      const m = masterRef.current;
      if (!c || !m) return;
      const horizon = c.currentTime + 0.3;
      VOICES.forEach((voice, vi) => {
        const cur = cursorRef.current[vi];
        let guard = 0;
        while (cur.time < horizon && guard++ < 64) {
          const [note, steps] = voice.notes[cur.idx];
          const dur = steps * STEP;
          if (note) playNote(c, m, voice.type, freq(note), cur.time, dur, voice.gain);
          cur.time += dur;
          cur.idx = (cur.idx + 1) % voice.notes.length;
        }
      });
    };
    schedule();
    timerRef.current = window.setInterval(schedule, 60);
  }, [playNote]);

  useEffect(() => {
    if (!ready) return;
    if (on) start();
    else stop();
    try {
      localStorage.setItem("a12-bgm", on ? "on" : "off");
    } catch {}
    return stop;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [on, ready]);

  if (!ready) return null;

  return (
    <button
      type="button"
      className={`bgm-toggle ${on ? "on" : ""}`}
      onClick={() => setOn((v) => !v)}
      aria-pressed={on}
      title={on ? "BGM を止める" : "BGM を鳴らす"}
    >
      <span className="bgm-note" aria-hidden>
        ♪
      </span>
      BGM {on ? "ON" : "OFF"}
    </button>
  );
}
