import { LoaderCircle } from 'lucide-react';

import { BrandMark } from '@/components/brand/BrandMark';

interface LoadingScreenProps {
  label?: string;
}

export function LoadingScreen({ label = 'Loading KERBSENTRA' }: LoadingScreenProps) {
  return (
    <div
      role="status"
      className="flex min-h-screen flex-col items-center justify-center gap-5 bg-ink-950 text-slate-300"
    >
      <span className="text-accent-400">
        <BrandMark className="h-16 w-16" />
      </span>
      <div className="flex items-center gap-2 text-sm">
        <LoaderCircle className="h-4 w-4 animate-spin text-accent-400" />
        {label}
      </div>
    </div>
  );
}
