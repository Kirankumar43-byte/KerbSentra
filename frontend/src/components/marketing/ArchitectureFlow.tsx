import {
  Activity,
  Bot,
  LayoutDashboard,
  Radio,
  ScanSearch,
  Waypoints,
  type LucideIcon,
} from 'lucide-react';

const steps: { label: string; detail: string; icon: LucideIcon }[] = [
  { label: 'Telemetry', detail: 'Windows, Sysmon, fixtures', icon: Radio },
  { label: 'Detection Engine', detail: 'Deterministic rules', icon: ScanSearch },
  { label: 'Correlation', detail: 'Shared evidence paths', icon: Waypoints },
  { label: 'Risk Analysis', detail: 'Explainable scoring', icon: Activity },
  { label: 'Investigation', detail: 'AI-assisted summaries', icon: Bot },
  { label: 'SOC Dashboard', detail: 'Permission-aware views', icon: LayoutDashboard },
];

export function ArchitectureFlow() {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-stretch">
      {steps.map(({ label, detail, icon: Icon }, index) => (
        <div key={label} className="flex flex-1 flex-col gap-3 md:flex-row md:items-center">
          <div className="panel-surface panel-hover min-w-0 flex-1 rounded-xl p-4 text-center">
            <span className="mx-auto grid h-10 w-10 place-items-center rounded-lg bg-brand-cyan/10 text-brand-cyan ring-1 ring-brand-cyan/20">
              <Icon className="h-5 w-5" aria-hidden="true" />
            </span>
            <p className="pt-3 text-xs font-semibold text-slate-100">{label}</p>
            <p className="pt-1 text-[11px] leading-relaxed text-slate-500">{detail}</p>
          </div>
          {index < steps.length - 1 ? (
            <div className="hidden h-px w-6 shrink-0 md:block">
              <span className="architecture-line block h-px w-full" aria-hidden="true" />
            </div>
          ) : null}
        </div>
      ))}
    </div>
  );
}
