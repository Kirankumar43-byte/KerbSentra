import type { InputHTMLAttributes } from 'react';

import { cn } from '@/lib/utils';

export function Input({
  className,
  type = 'text',
  ...props
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      type={type}
      className={cn(
        'h-10 w-full rounded-md border border-line bg-canvas/70 px-3 text-sm text-foreground transition-colors duration-200 placeholder:text-subtle focus-visible:border-accent-500 disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  );
}
