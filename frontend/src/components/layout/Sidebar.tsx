import { NavLink } from 'react-router-dom';

import { BrandHeader } from '@/components/brand/BrandHeader';
import { navigationItems } from '@/config/navigation';
import { useAuth } from '@/hooks/useAuth';
import { cn } from '@/lib/utils';

interface SidebarProps {
  onNavigate?: () => void;
}

export function Sidebar({ onNavigate }: SidebarProps) {
  const { user } = useAuth();
  const permissions = user?.permissions ?? [];
  const items = navigationItems.filter(
    ({ permission }) => !permission || permissions.includes(permission),
  );

  return (
    <div className="flex h-full flex-col gap-6 border-r border-ink-700/70 bg-ink-950/80 p-4">
      <div className="px-2 pt-2">
        <BrandHeader subtitle="Security operations" />
      </div>
      <nav aria-label="Primary navigation" className="flex flex-col gap-1">
        <p className="px-3 pb-2 text-xs font-semibold tracking-widest text-slate-500 uppercase">
          Workspace
        </p>
        {items.map(({ label, to, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-accent-500/12 text-accent-300 ring-1 ring-accent-500/25'
                  : 'text-slate-400 hover:bg-ink-800/70 hover:text-slate-100',
              )
            }
          >
            <Icon className="h-4 w-4" aria-hidden="true" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto rounded-lg border border-ink-700/70 bg-ink-900/60 p-3 text-xs text-slate-500">
        KERBSENTRA console. Navigation is filtered by the permissions returned for this operator.
      </div>
    </div>
  );
}
