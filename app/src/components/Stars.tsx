/** スキルの熟練度を ★ で表示する(★5 = 本編4ステップ + 裏ステージ) */
export function Stars({ value, max = 5 }: { value: number; max?: number }) {
  return (
    <span className="stars" title={`熟練度 ${value}/${max}`}>
      {"★".repeat(value)}
      <span className="stars-empty">{"★".repeat(Math.max(0, max - value))}</span>
    </span>
  );
}
