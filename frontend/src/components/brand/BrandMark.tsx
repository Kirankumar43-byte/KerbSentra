import { cn } from '@/lib/utils';

interface BrandMarkProps {
  className?: string;
}

export function BrandMark({ className }: BrandMarkProps) {
  return (
    <svg
      viewBox="0 0 48 48"
      role="img"
      aria-label="KERBSENTRA mark"
      className={cn('h-9 w-9', className)}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M24 3.5 41 10v13.4c0 10.2-6.8 17.8-17 21.1C13.8 41.2 7 33.6 7 23.4V10L24 3.5Z"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path
        d="M18 15.5v17M18 24l10-8.5M18.8 25.5 30 33"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="34" cy="14" r="2.5" fill="currentColor" />
      <circle cx="34" cy="33" r="2.5" fill="currentColor" />
      <path d="M34 16.5v14" stroke="currentColor" strokeWidth="1.5" strokeDasharray="2 3" />
    </svg>
  );
}
