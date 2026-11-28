import { ArrowRight, Menu, ShieldCheck } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { BrandMark } from '@/components/brand/BrandMark';
import { ThemeToggle } from '@/components/common/ThemeToggle';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';

const links = [
  { label: 'Platform', href: '#platform' },
  { label: 'How It Works', href: '#workflow' },
  { label: 'Capabilities', href: '#features' },
  { label: 'SOC Preview', href: '#preview' },
  { label: 'Architecture', href: '#architecture' },
  { label: 'Demo', href: '#demo' },
];

export function PublicNavbar() {
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 border-b border-ink-700/50 bg-canvas/80 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link to="/" className="flex shrink-0 items-center gap-3" aria-label="KERBSENTRA home">
          <span className="text-brand-cyan">
            <BrandMark className="h-8 w-8" />
          </span>
          <span className="text-sm font-bold tracking-[0.22em] text-slate-100">KERBSENTRA</span>
        </Link>

        <nav aria-label="Public navigation" className="hidden items-center gap-5 xl:flex">
          {links.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-xs font-medium tracking-wide text-slate-400 transition-colors hover:text-brand-cyan"
            >
              {link.label}
            </a>
          ))}
        </nav>

        <div className="hidden items-center gap-2 lg:flex">
          <ThemeToggle />
          <Button asChild variant="ghost" size="sm">
            <Link to="/login">Login</Link>
          </Button>
          <Button asChild size="sm">
            <Link to="/dashboard" className="gap-2">
              Open Console
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </div>

        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="lg:hidden"
          aria-label="Open public navigation"
          onClick={() => setOpen(true)}
        >
          <Menu className="h-5 w-5" />
        </Button>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Navigation</DialogTitle>
            <DialogDescription>Explore KERBSENTRA sections or open the console.</DialogDescription>
          </DialogHeader>
          <nav aria-label="Mobile public navigation" className="grid gap-1">
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className="rounded-md px-3 py-2 text-sm text-slate-300 hover:bg-ink-800 hover:text-brand-cyan"
              >
                {link.label}
              </a>
            ))}
          </nav>
          <div className="grid gap-2 pt-2">
            <div className="flex justify-end">
              <ThemeToggle />
            </div>
            <Button asChild variant="outline">
              <Link to="/login" onClick={() => setOpen(false)}>
                Login
              </Link>
            </Button>
            <Button asChild onClick={() => setOpen(false)}>
              <Link to="/dashboard">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Open Console
              </Link>
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </header>
  );
}
