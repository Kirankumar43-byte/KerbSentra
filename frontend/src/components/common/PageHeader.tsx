import type { ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  description: string;
  actions?: ReactNode;
}

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-ink-700/60 bg-panel/35 p-5 backdrop-blur sm:flex-row sm:items-end sm:justify-between">
      <div className="space-y-1.5">
        <p className="text-[11px] font-semibold tracking-[0.22em] text-brand-cyan uppercase">
          Security Operations
        </p>
        <h2 className="text-2xl font-semibold tracking-tight text-slate-100">{title}</h2>
        <p className="max-w-3xl text-sm leading-6 text-slate-400">{description}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}
