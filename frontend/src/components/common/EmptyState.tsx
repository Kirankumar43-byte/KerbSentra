import { SearchX } from 'lucide-react';
import type { ReactNode } from 'react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="flex min-h-40 flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-ink-700/80 bg-ink-950/30 p-6 text-center">
      <span className="grid h-10 w-10 place-items-center rounded-full bg-ink-800 text-slate-400">
        <SearchX className="h-5 w-5" aria-hidden="true" />
      </span>
      <div className="space-y-1">
        <p className="text-sm font-medium text-slate-200">{title}</p>
        <p className="max-w-md text-xs text-slate-500">{description}</p>
      </div>
      {action}
    </div>
  );
}
