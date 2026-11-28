import { cn } from '@/lib/utils';

export type SparklineTone = 'cyan' | 'blue' | 'amber' | 'green' | 'red' | 'violet';

const toneClasses: Record<SparklineTone, string> = {
  cyan: 'text-brand-cyan',
  blue: 'text-brand-blue',
  amber: 'text-warning',
  green: 'text-success',
  red: 'text-critical',
  violet: 'text-brand-violet',
};

interface SparklineProps {
  values: number[];
  label: string;
  tone?: SparklineTone;
  className?: string;
}

export function Sparkline({ values, label, tone = 'cyan', className }: SparklineProps) {
  if (values.length === 0) {
    return null;
  }

  const max = Math.max(...values, 1);
  const min = Math.min(...values, 0);
  const span = max - min || 1;
  const points = values
    .map((value, index) => {
      const x = values.length === 1 ? 60 : (index / (values.length - 1)) * 118 + 1;
      const y = 33 - ((value - min) / span) * 28;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <svg
      viewBox="0 0 120 36"
      className={cn('h-9 w-28', toneClasses[tone], className)}
      role="img"
      aria-label={label}
    >
      <path d={`M${points}`} fill="none" stroke="currentColor" strokeWidth="2" opacity="0.85" />
      <circle
        cx={values.length === 1 ? 60 : 119}
        cy={33 - ((values[values.length - 1] - min) / span) * 28}
        r="2.5"
        fill="currentColor"
      />
    </svg>
  );
}
