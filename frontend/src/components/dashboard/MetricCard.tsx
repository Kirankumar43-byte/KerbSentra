import type { LucideIcon } from 'lucide-react';

import { AnimatedNumber } from '@/components/common/AnimatedNumber';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

type Tone = 'cyan' | 'blue' | 'amber' | 'green';

const toneClasses: Record<Tone, string> = {
  cyan: 'text-brand-cyan ring-brand-cyan/20 bg-brand-cyan/10',
  blue: 'text-brand-blue ring-brand-blue/20 bg-brand-blue/10',
  amber: 'text-warning ring-warning/20 bg-warning/10',
  green: 'text-success ring-success/20 bg-success/10',
};

interface MetricCardProps {
  label: string;
  value: number;
  suffix?: string;
  icon: LucideIcon;
  tone?: Tone;
  hint?: string;
  demoLabel?: boolean;
  animate?: boolean;
}

export function MetricCard({
  label,
  value,
  suffix,
  icon: Icon,
  tone = 'cyan',
  hint,
  demoLabel = false,
  animate = true,
}: MetricCardProps) {
  return (
    <div className="panel-surface panel-hover rounded-xl p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium tracking-wide text-slate-400 uppercase">{label}</p>
          <p className="metric-value mt-3 text-3xl font-semibold tracking-tight">
            {animate ? (
              <AnimatedNumber value={value} suffix={suffix} />
            ) : (
              `${value.toLocaleString()}${suffix ?? ''}`
            )}
          </p>
        </div>
        <span
          className={cn(
            'grid h-10 w-10 shrink-0 place-items-center rounded-lg ring-1',
            toneClasses[tone],
          )}
        >
          <Icon className="h-5 w-5" aria-hidden="true" />
        </span>
      </div>
      {hint ? <p className="mt-3 text-xs text-slate-500">{hint}</p> : null}
      {demoLabel ? (
        <Badge variant="warning" className="mt-4">
          DEMO DATA
        </Badge>
      ) : null}
    </div>
  );
}
