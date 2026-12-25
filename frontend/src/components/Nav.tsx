"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  { href: "/", label: "Today", also: ["/best-bets/", "/game/"] },
  { href: "/players/", label: "Players", also: [] },
  { href: "/picks/", label: "My picks", also: [] },
  { href: "/results/", label: "Results", also: [] },
  { href: "/matchup/", label: "Matchup", also: [] },
];

export function Nav() {
  const path = usePathname();
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-page">
      <nav aria-label="Main" className="mx-auto flex max-w-6xl items-center overflow-x-auto px-2 sm:gap-6 sm:px-4">
        <Link href="/" className="mr-2 flex items-center gap-2 font-display text-xl font-semibold max-sm:hidden">
          <svg viewBox="0 0 24 24" className="size-6" aria-hidden>
            <rect x="2" y="13" width="5" height="9" rx="1" className="fill-track" />
            <rect x="9.5" y="8" width="5" height="14" rx="1" className="fill-track" />
            <rect x="17" y="2" width="5" height="20" rx="1" className="fill-pick" />
          </svg>
          Probability
        </Link>
        {PAGES.map((page) => {
          const isCurrent = path === page.href || page.also.includes(path);
          return (
            <Link
              key={page.href}
              href={page.href}
              aria-current={isCurrent ? "page" : undefined}
              className="shrink-0 border-b-2 border-transparent px-2 py-3.5 font-medium text-muted hover:text-ink aria-[current=page]:border-pick aria-[current=page]:text-ink"
            >
              {page.label}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}
