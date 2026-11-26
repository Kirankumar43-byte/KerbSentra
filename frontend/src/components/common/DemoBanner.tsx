import { FlaskConical } from 'lucide-react';

import { cn } from '@/lib/utils';

interface DemoBannerProps {
  className?: string;
}

export function DemoBanner({ className }: DemoBannerProps) {
  return (
    <div
      role="status"
      className={cn(
        'flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-amber-500/25 bg-amber-500/10 px-4 py-2 text-xs text-amber-100',
        className,
      )}
    >
      <span className="inline-flex items-center gap-2 font-semibold tracking-[0.12em]">
        <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
        DEMO ENVIRONMENT
      </span>
      <span className="text-amber-200/75">
        Synthetic demonstration data only. Not live telemetry.
      </span>
    </div>
  );
}
