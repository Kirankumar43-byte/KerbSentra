import type { DemoSeverity } from '@/data/demoData';
import { cn } from '@/lib/utils';

export type SeverityFilterValue = 'all' | DemoSeverity;

const options: { value: SeverityFilterValue; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'critical', label: 'Critical' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
];

interface SeverityFilterProps {
  value: SeverityFilterValue;
  onChange: (value: SeverityFilterValue) => void;
  counts: Record<SeverityFilterValue, number>;
}

export function SeverityFilter({ value, onChange, counts }: SeverityFilterProps) {
  return (
    <div role="group" aria-label="Filter by severity" className="flex flex-wrap gap-2">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          onClick={() => onChange(option.value)}
          className={cn(
            'rounded-full border px-3 py-1 text-[11px] font-semibold tracking-wide transition-colors uppercase',
            value === option.value
              ? 'border-brand-cyan/50 bg-brand-cyan/15 text-brand-cyan'
              : 'border-ink-700 bg-transparent text-slate-500 hover:border-brand-cyan/40 hover:text-brand-cyan',
          )}
        >
          {option.label}
          <span className="pl-1.5 font-mono text-[10px] opacity-70">{counts[option.value]}</span>
        </button>
      ))}
    </div>
  );
}
