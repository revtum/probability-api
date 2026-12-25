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
  description: "NBA player and win predictions, checked against real results.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main className="mx-auto max-w-6xl px-4 py-8">{children}</main>
        <footer className="mx-auto mt-6 max-w-6xl border-t border-line px-4 py-6 text-sm text-muted">
          <p className="max-w-3xl">
            Predictions are estimates from past games and the latest loaded injury report, not
            guarantees. Any bet can lose, so only bet what you can afford to lose. If it stops being
            fun, call 1-800-GAMBLER in the US. Player data:{" "}
            <a href="https://github.com/sportsdataverse/sportsdataverse-data" className="underline">
              SportsDataverse
            </a>{" "}
            (CC BY 4.0).
          </p>
        </footer>
      </body>
    </html>
  );
}
