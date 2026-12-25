"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  { href: "/", label: "Picks" },
  { href: "/best-bets/", label: "Best bets" },
  { href: "/players/", label: "Players" },
  { href: "/results/", label: "Results" },
  { href: "/matchup/", label: "Matchup" },
];

export function Nav() {
  const path = usePathname();
  return (
    <nav className="border-b border-line bg-surface">
      <div className="mx-auto flex max-w-5xl flex-wrap items-baseline gap-x-8 gap-y-1 px-4 py-3">
        <span className="font-display text-xl font-semibold">Probability</span>
        <ul className="flex flex-wrap gap-x-6">
          {PAGES.map((page) => {
            const isCurrent = path.replace(/\/$/, "") === page.href.replace(/\/$/, "");
            return (
              <li key={page.href}>
                <Link
                  href={page.href}
                  // On Windows, Next.js saves its preload files under names it then can't find.
                  prefetch={false}
                  aria-current={isCurrent ? "page" : undefined}
                  className="border-b-2 border-transparent py-1 text-muted hover:text-ink aria-[current]:border-pick aria-[current]:text-ink"
                >
                  {page.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </nav>
  );
}
