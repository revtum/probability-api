import type { ReactNode } from "react";
import { plural } from "@/lib/format";
import type { PageMeta } from "@/lib/types";

export function PageHeading({ title, children }: { title: string; children: ReactNode }) {
  return (
    <header className="mb-6 max-w-2xl">
      <h1 className="font-display text-4xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-2 text-muted">{children}</p>
    </header>
  );
}

interface Choice<T extends string> {
  value: T;
  label: string;
}

/** A row of buttons where one is chosen. */
export function Choices<T extends string>(props: {
  label: string;
  value: T;
  options: Choice<T>[];
  onChange: (value: T) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-1 text-sm text-muted">{props.label}</legend>
      <div className="inline-flex rounded-md border border-line bg-surface p-0.5">
        {props.options.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={option.value === props.value}
            onClick={() => props.onChange(option.value)}
            className="rounded px-3 py-1.5 text-sm font-medium text-muted hover:text-ink aria-pressed:bg-ink aria-pressed:text-page"
          >
            {option.label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export function Select(props: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <label className="block text-sm text-muted">
      <span className="mb-1 block">{props.label}</span>
      <select
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
        className="h-[38px] w-full rounded-md border border-line bg-surface px-3 text-ink"
      >
        {props.children}
      </select>
    </label>
  );
}

export function Loading() {
  return (
    <p role="status" className="py-10 text-muted">
      Loading…
    </p>
  );
}

export function Problem({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="rounded-md border border-line bg-surface p-5">
      <p>{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-md bg-ink px-4 py-2 text-sm font-medium text-page"
      >
        Try again
      </button>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="border-t border-line py-10 text-muted">{children}</p>;
}

export function Search(props: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block text-sm text-muted">
      <span className="mb-1 block">{props.label}</span>
      <input
        type="search"
        maxLength={50}
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
        className="h-[38px] w-56 rounded-md border border-line bg-surface px-3 text-ink"
      />
    </label>
  );
}

/** How many items there are, with buttons for the other pages. */
export function Pager(props: { meta: PageMeta; word: string; onChange: (page: number) => void }) {
  const { page, totalItems, totalPages } = props.meta;
  return (
    <div className="mt-4 flex items-center justify-between gap-4 text-sm">
      <p className="text-muted">
        {plural(totalItems, props.word)}, page {page} of {totalPages}
      </p>
      <div className="flex gap-2">
        <PageButton disabled={page <= 1} onClick={() => props.onChange(page - 1)}>
          Previous
        </PageButton>
        <PageButton disabled={page >= totalPages} onClick={() => props.onChange(page + 1)}>
          Next
        </PageButton>
      </div>
    </div>
  );
}

function PageButton(props: { disabled: boolean; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      disabled={props.disabled}
      onClick={props.onClick}
      className="rounded-md border border-line bg-surface px-4 py-2 font-medium disabled:opacity-40"
    >
      {props.children}
    </button>
  );
}
