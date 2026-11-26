import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import type { DemoSeverity } from '@/data/demoData';

export interface TimelineItem {
  id: string;
  title: string;
  detail: string;
  time: string;
  severity?: DemoSeverity;
}

interface ActivityTimelineProps {
  items: TimelineItem[];
}

export function ActivityTimeline({ items }: ActivityTimelineProps) {
  return (
    <ol className="relative space-y-5 pl-6">
      <span className="absolute top-2 bottom-2 left-[7px] w-px bg-ink-700" aria-hidden="true" />
      {items.map((item) => (
        <li key={item.id} className="relative">
          <span className="absolute top-1.5 -left-6 h-3.5 w-3.5 rounded-full border-2 border-brand-cyan bg-ink-950 shadow-[0_0_0_4px_rgba(34,211,238,0.08)]" />
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm font-medium text-slate-200">{item.title}</p>
            {item.severity ? <SeverityBadge severity={item.severity} /> : null}
          </div>
          <p className="pt-1 text-xs text-slate-400">{item.detail}</p>
          <p className="pt-1 font-mono text-[11px] text-slate-500">{item.time}</p>
        </li>
      ))}
    </ol>
  );
}
