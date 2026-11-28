import { cva, type VariantProps } from 'class-variance-authority';
import type { HTMLAttributes } from 'react';

import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium',
  {
    variants: {
      variant: {
        default: 'border-accent-500/40 bg-accent-500/10 text-accent-300',
        neutral: 'border-line bg-ink-800/70 text-slate-300',
        success: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300',
        warning: 'border-amber-500/35 bg-amber-500/10 text-amber-300',
        danger: 'border-red-500/35 bg-red-500/10 text-red-300',
        info: 'border-cyan-500/35 bg-cyan-500/10 text-cyan-300',
        purple: 'border-violet-500/35 bg-violet-500/10 text-violet-300',
      },
    },
    defaultVariants: { variant: 'default' },
  },
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
