import { Badge } from '@/components/ui/badge';
import type { DemoSeverity } from '@/data/demoData';

interface SeverityBadgeProps {
  severity: DemoSeverity;
}

const variants = {
  critical: 'danger',
  high: 'warning',
  medium: 'info',
  low: 'success',
} as const;

export function SeverityBadge({ severity }: SeverityBadgeProps) {
  return (
    <Badge variant={variants[severity]} className="capitalize">
      {severity}
    </Badge>
  );
}
