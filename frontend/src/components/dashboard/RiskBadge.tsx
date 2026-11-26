import { SeverityBadge } from '@/components/dashboard/SeverityBadge';
import type { DemoSeverity } from '@/data/demoData';

interface RiskBadgeProps {
  score: number;
  level: DemoSeverity;
}

export function RiskBadge({ score, level }: RiskBadgeProps) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="font-mono text-sm font-semibold text-slate-100">{score}</span>
      <SeverityBadge severity={level} />
    </span>
  );
}
