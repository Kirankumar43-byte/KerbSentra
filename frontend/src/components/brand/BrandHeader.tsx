import { Link } from 'react-router-dom';

import { BrandMark } from '@/components/brand/BrandMark';
import { cn } from '@/lib/utils';

interface BrandHeaderProps {
  className?: string;
  subtitle?: string;
}

export function BrandHeader({ className, subtitle }: BrandHeaderProps) {
  return (
    <Link to="/" className={cn('flex items-center gap-3', className)} aria-label="KERBSENTRA home">
      <span className="text-accent-400">
        <BrandMark />
      </span>
      <span className="flex flex-col">
        <span className="text-base font-bold tracking-[0.18em] text-slate-100">KERBSENTRA</span>
        {subtitle ? <span className="text-xs text-slate-400">{subtitle}</span> : null}
      </span>
    </Link>
  );
}
