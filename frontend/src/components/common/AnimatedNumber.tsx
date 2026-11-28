import { useEffect, useState } from 'react';

import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion';

interface AnimatedNumberProps {
  value: number;
  suffix?: string;
  durationMs?: number;
}

export function AnimatedNumber({ value, suffix = '', durationMs = 900 }: AnimatedNumberProps) {
  const reducedMotion = usePrefersReducedMotion();
  const [displayed, setDisplayed] = useState(0);

  useEffect(() => {
    if (reducedMotion) return;

    let frame = 0;
    const startedAt = performance.now();
    const tick = (now: number) => {
      const progress = Math.min((now - startedAt) / durationMs, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayed(value * eased);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [durationMs, reducedMotion, value]);

  return (
    <>
      {Math.round(reducedMotion ? value : displayed).toLocaleString()}
      {suffix}
    </>
  );
}
