import type { Metadata } from "next";
import Link from "next/link";
import { Bgm } from "@/components/Bgm";
import { PlayerBar } from "@/components/PlayerBar";
import { RewardToast } from "@/components/RewardToast";
import "./globals.css";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "A12 ハッキングトレーニング",
  description: "ハッカーの手法を安全な環境で学び、組織を守るホワイトハッカーになるための学習アプリ",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja">
      <head>
        {/* ドット絵フォント(DotGothic16)。ブラウザ側で読み込みます */}
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        <header className="site-header">
          <Link href="/" className="logo">
            A12 ハッキングトレーニング
          </Link>
          <PlayerBar />
        </header>
        <main className="container">{children}</main>
        <Bgm />
        <RewardToast />
        <footer className="site-footer">
          学んだ手法は、自分が管理する環境か、書面で許可を得た環境でのみ使ってください。許可のないシステムへの攻撃は不正アクセス禁止法などの法令違反になります。
        </footer>
      </body>
    </html>
  );
}
