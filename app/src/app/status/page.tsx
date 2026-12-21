import Link from "next/link";
import { Stars } from "@/components/Stars";
import { UraBadge } from "@/components/UraBadge";
import { WipeSaveButton } from "@/components/WipeSaveButton";
import { getPlayer, maxTopicXp, titleForLevel, XP, xpToReach } from "@/lib/rpg";

export const dynamic = "force-dynamic";

const TITLE_LEVELS = [1, 3, 5, 7, 9, 11, 13, 16];

export default async function StatusPage() {
  const p = await getPlayer();
  const toNext = p.nextLevelXp ? p.nextLevelXp - p.xp : 0;
  const statMax = Math.max(100, p.stats.atk, p.stats.def, p.stats.int);

  return (
    <>
      <p className="breadcrumb">
        <Link href="/">ワールドマップ</Link> / ステータス
      </p>
      <h1>ステータス</h1>

      <section className="status-card">
        <div className="status-level">
          <span className="big-level">Lv {p.level}</span>
          <span className="status-title">{p.title}</span>
        </div>
        <p>
          累計 {p.xp} EXP{p.nextLevelXp ? ` — 次のレベルまであと ${toNext} EXP` : " — 最大レベルに到達しました"}
        </p>
        <dl className="stat-list">
          {(
            [
              ["攻撃力 ATK", p.stats.atk, "演習ラボ・裏ステージで取ったフラグ"],
              ["防御力 DEF", p.stats.def, "防御を完了したテーマ"],
              ["知力 INT", p.stats.int, "解説の読了とクイズの合格"],
            ] as const
          ).map(([label, value, note]) => (
            <div key={label} className="stat">
              <dt>{label}</dt>
              <dd>
                <span className="stat-bar">
                  <span className="stat-fill" style={{ width: `${Math.round((value / statMax) * 100)}%` }} />
                </span>
                <span className="stat-value">{value}</span>
                <span className="muted">{note}</span>
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <h2>スキル</h2>
      <table className="skill-table">
        <thead>
          <tr>
            <th>スキル</th>
            <th>熟練度</th>
            <th>経験値</th>
            <th>裏ステージ</th>
          </tr>
        </thead>
        <tbody>
          {p.topics.map((t) => {
            const max = maxTopicXp(t.topic);
            return (
              <tr key={t.topic.slug}>
                <td>
                  <Link href={`/topics/${t.topic.slug}`}>{t.topic.skill}</Link>
                </td>
                <td>
                  <Stars value={t.stars} />
                </td>
                <td className="muted">
                  {t.xp} / {max.main + max.ura}
                </td>
                <td>
                  <UraBadge state={t.ura} requiredLevel={t.topic.ura?.requiredLevel} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <h2>称号</h2>
      <ul className="title-list">
        {TITLE_LEVELS.map((lv) => (
          <li key={lv} className={p.level >= lv ? "got" : ""}>
            <span className="muted">Lv {lv}〜</span> {p.level >= lv ? titleForLevel(lv) : "???"}
            <span className="muted"> (累計 {xpToReach(lv)} EXP)</span>
          </li>
        ))}
      </ul>

      <h2>経験値の獲得ルール</h2>
      <table className="skill-table">
        <tbody>
          <tr><td>修行(解説を読み終える)</td><td>+{XP.explain}</td></tr>
          <tr><td>試練(クイズに合格)/ 満点ボーナス</td><td>+{XP.quizPass} / +{XP.quizPerfect}</td></tr>
          <tr><td>実戦(フラグ1つ)</td><td>+{XP.flag}</td></tr>
          <tr><td>守護(防御を完了)</td><td>+{XP.defense}</td></tr>
          <tr><td>ステージ本編クリアボーナス</td><td>+{XP.topicClear}</td></tr>
          <tr><td>裏ステージ(フラグ1つ)/ 制覇ボーナス</td><td>+{XP.uraFlag} / +{XP.uraClear}</td></tr>
        </tbody>
      </table>
      <p className="muted">
        経験値は進捗から計算しています。テーマの進捗をリセットすると、そのテーマで得た経験値も戻ります。
      </p>

      <h2>セーブデータ</h2>
      <p className="muted">
        すべての進捗(全テーマ)を消して、レベルを 1 から始め直します。クイズの最高点などの記録もすべて消え、元には戻せません。
      </p>
      <WipeSaveButton />
    </>
  );
}
