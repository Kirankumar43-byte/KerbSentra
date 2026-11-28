import { NavLink } from 'react-router-dom';

import { BrandHeader } from '@/components/brand/BrandHeader';
import { navigationItems } from '@/config/navigation';
import { useAuth } from '@/hooks/useAuth';
import { cn } from '@/lib/utils';

interface SidebarProps {
  onNavigate?: () => void;
  collapsed?: boolean;
}

export function Sidebar({ onNavigate, collapsed = false }: SidebarProps) {
  const { user } = useAuth();
  const permissions = user?.permissions ?? [];
  const items = navigationItems.filter(
    ({ permission }) => !permission || permissions.includes(permission),
  );

  return (
    <div
      className={cn(
        'flex h-full flex-col gap-6 border-r border-ink-700/70 bg-sidebar/90 p-4 backdrop-blur-xl',
        collapsed && 'items-center px-3',
      )}
    >
      <div className={cn('px-2 pt-2', collapsed && 'px-0')}>
        <BrandHeader
          compact={collapsed}
          subtitle={collapsed ? undefined : 'Security operations'}
          to="/dashboard"
        />
      </div>
      <nav aria-label="Primary navigation" className="flex w-full flex-col gap-1">
        <p
          className={cn(
            'px-3 pb-2 text-xs font-semibold tracking-widest text-slate-500 uppercase',
            collapsed && 'sr-only',
          )}
        >
          Workspace
        </p>
        {items.map(({ label, to, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            title={collapsed ? label : undefined}
            aria-label={collapsed ? label : undefined}
            className={({ isActive }) =>
              cn(
                'flex items-center rounded-lg text-sm font-medium transition-colors duration-200',
                collapsed ? 'h-10 w-10 justify-center' : 'gap-3 px-3 py-2.5',
                isActive
                  ? 'bg-brand-cyan/10 text-brand-cyan ring-1 ring-brand-cyan/25'
                  : 'text-slate-400 hover:bg-surface/70 hover:text-slate-100',
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            {collapsed ? null : label}
          </NavLink>
        ))}
      </nav>
      <div
        className={cn(
          'mt-auto rounded-lg border border-ink-700/70 bg-ink-900/60 p-3 text-xs text-slate-500',
          collapsed && 'hidden',
        )}
      >
        KERBSENTRA console. Navigation is filtered by the permissions returned for this operator.
      </div>
    </div>
  );
}
