/** README の学習カリキュラム。slug があるテーマは教材が用意されている。 */
export type CurriculumItem = { number: number; title: string; slug?: string };

export const curriculum: CurriculumItem[] = [
  { number: 1, title: "偵察と情報収集", slug: "recon" },
  { number: 2, title: "SQL インジェクション", slug: "sqli" },
  { number: 3, title: "クロスサイトスクリプティング (XSS)", slug: "xss" },
  { number: 4, title: "認証・セッション管理の不備", slug: "auth" },
  { number: 5, title: "アクセス制御の不備 (IDOR)", slug: "idor" },
  { number: 6, title: "CSRF", slug: "csrf" },
  { number: 7, title: "SSRF", slug: "ssrf" },
  { number: 8, title: "OS コマンドインジェクション", slug: "cmdi" },
  { number: 9, title: "脆弱な依存ライブラリ", slug: "deps" },
  { number: 10, title: "ログと監視", slug: "logging" },
];

/** label は学習内容、rpg は RPG 風の呼び名 */
export const steps = [
  { id: "explain", label: "解説", rpg: "修行" },
  { id: "quiz", label: "クイズ", rpg: "試練" },
  { id: "lab", label: "演習ラボ", rpg: "実戦" },
  { id: "defense", label: "防御", rpg: "守護" },
] as const;

export type StepId = (typeof steps)[number]["id"];

export function isStepId(value: string): value is StepId {
  return steps.some((s) => s.id === value);
}
