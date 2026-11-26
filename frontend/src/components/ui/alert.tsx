import type { HTMLAttributes } from 'react';

import { cn } from '@/lib/utils';

export function Alert({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      role="alert"
      className={cn('rounded-lg border border-ink-700 bg-ink-900/80 p-4 text-sm', className)}
      {...props}
    />
  );
}
