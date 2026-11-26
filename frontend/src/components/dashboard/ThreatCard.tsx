import type { ReactNode } from 'react';

import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import type { DemoSeverity } from '@/data/demoData';

interface ThreatCardProps {
  title: string;
  description: string;
  severity: DemoSeverity;
  tag: string;
  children?: ReactNode;
}

export function ThreatCard({ title, description, severity, tag, children }: ThreatCardProps) {
  return (
    <div className="panel-surface panel-hover rounded-xl p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-100">{title}</p>
          <p className="pt-1 text-xs leading-relaxed text-slate-400">{description}</p>
        </div>
        <SeverityBadge severity={severity} />
      </div>
      <p className="mt-4 font-mono text-[11px] tracking-wide text-brand-cyan uppercase">{tag}</p>
      {children ? <div className="mt-3 text-xs text-slate-500">{children}</div> : null}
    </div>
  );
}
