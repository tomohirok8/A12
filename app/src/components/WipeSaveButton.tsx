"use client";

import { useRef, useState, useTransition } from "react";
import { resetAll } from "@/lib/actions";

/**
 * 「セーブデータを消す」ボタン。
 * 押すと不穏なオリジナルの効果音(Web Audio でその場合成。既存曲の再現ではない)が鳴り、
 * 確認ウィンドウを出す。実際に消すのは確認後。
 */
export function WipeSaveButton() {
  const [confirming, setConfirming] = useState(false);
  const [pending, startTransition] = useTransition();
  const ctxRef = useRef<AudioContext | null>(null);

  // 不穏な効果音:低いうなり + 不協和音(三全音)+ 下降する悲鳴。ドキッとさせるオリジナル。
  const playCurse = () => {
    const Ctx = typeof window !== "undefined" && (window.AudioContext || (window as any).webkitAudioContext);
    if (!Ctx) return;
    try {
      const ctx: AudioContext = new Ctx();
      ctxRef.current = ctx;
      const master = ctx.createGain();
      master.gain.value = 0.55;
      master.connect(ctx.destination);
      const t0 = ctx.currentTime + 0.02;
      const DUR = 1.9;

      const tone = (
        type: OscillatorType,
        from: number,
        to: number,
        peak: number,
        start: number,
        dur: number,
      ) => {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = type;
        osc.frequency.setValueAtTime(from, start);
        if (to !== from) osc.frequency.exponentialRampToValueAtTime(Math.max(1, to), start + dur);
        g.gain.setValueAtTime(0.0001, start);
        g.gain.exponentialRampToValueAtTime(peak, start + 0.08);
        g.gain.setValueAtTime(peak, start + dur * 0.55);
        g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
        osc.connect(g).connect(master);
        osc.start(start);
        osc.stop(start + dur + 0.05);
        return osc;
      };

      // 低いうなり(ドローン)
      tone("sawtooth", 58, 52, 0.3, t0, DUR);
      // 三全音の不協和(58 : 82 ≒ √2)。ざらついた不安感
      tone("square", 82, 78, 0.12, t0, DUR);
      tone("square", 61.5, 58, 0.1, t0 + 0.05, DUR - 0.1); // さらに短2度でにごりを足す
      // 下降する「悲鳴」。高い所から急降下してゾクッとさせる
      const wail = tone("sawtooth", 340, 70, 0.18, t0 + 0.04, 1.4);
      // 悲鳴にビブラート(震え)をかける
      const lfo = ctx.createOscillator();
      const lg = ctx.createGain();
      lfo.frequency.value = 7.5;
      lg.gain.value = 14;
      lfo.connect(lg).connect(wail.frequency);
      lfo.start(t0);
      lfo.stop(t0 + 1.5);
      // 最後に「ドンッ」と沈む一撃
      tone("triangle", 120, 40, 0.4, t0 + DUR - 0.25, 0.45);

      window.setTimeout(() => {
        ctx.close().catch(() => {});
        ctxRef.current = null;
      }, (DUR + 0.5) * 1000);
    } catch {
      /* 音が出せない環境でも機能は動く */
    }
  };

  const onFirstClick = () => {
    playCurse();
    setConfirming(true);
  };

  const onConfirm = () => {
    startTransition(async () => {
      await resetAll();
      setConfirming(false);
    });
  };

  return (
    <div className="wipe-save">
      {!confirming ? (
        <button type="button" className="button danger wipe-button" onClick={onFirstClick}>
          💀 セーブデータを消す
        </button>
      ) : (
        <div className="wipe-confirm" role="alertdialog" aria-label="セーブデータの消去確認">
          <p className="wipe-omen">……セーブデータが きえようとしている!</p>
          <p className="wipe-ask">
            本当に <strong>すべての進捗</strong>を消しますか? レベルは <strong>1</strong> に戻り、元には戻せません。
          </p>
          <div className="wipe-actions">
            <button type="button" className="button danger" onClick={onConfirm} disabled={pending}>
              {pending ? "消しています…" : "はい、消す"}
            </button>
            <button type="button" className="button secondary" onClick={() => setConfirming(false)} disabled={pending}>
              やめる
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
