import "@fontsource/barlow/400.css";
import "@fontsource/barlow/500.css";
import "@fontsource/barlow/600.css";
import "@fontsource/barlow-condensed/600.css";
import "./globals.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Nav } from "@/components/Nav";

export const metadata: Metadata = {
  title: "Probability: NBA predictions",
  description: "NBA win predictions, checked against real results.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
        <footer className="mx-auto max-w-5xl px-4 pb-10 text-sm text-muted">
          Predictions are estimates from past scores, player stats and the latest loaded injury
          report, not guarantees. Questionable players are expected to play. They haven&apos;t been
          compared with bookmakers&apos; odds. Player data:{" "}
          <a href="https://github.com/sportsdataverse/sportsdataverse-data" className="underline">
            SportsDataverse
          </a>{" "}
          (CC BY 4.0).
        </footer>
      </body>
    </html>
  );
}
