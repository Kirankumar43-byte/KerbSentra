import {
  Activity,
  Bell,
  BookOpen,
  Building2,
  Computer,
  Crosshair,
  Crown,
  Fingerprint,
  Gauge,
  Network,
  PlugZap,
  Radio,
  Route,
  ScanFace,
  ShieldCheck,
  ShieldAlert,
  Sparkles,
  Target,
  UsersRound,
  Waypoints,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

export interface NavigationItem {
  label: string;
  to: string;
  icon: LucideIcon;
  permission?: string;
  end?: boolean;
}

export const navigationItems: NavigationItem[] = [
  { label: 'Overview', to: '/dashboard', icon: Gauge, permission: 'users.read', end: true },
  { label: 'Live Events', to: '/live-events', icon: Radio, permission: 'events.read' },
  {
    label: 'Telemetry Health',
    to: '/telemetry-health',
    icon: ShieldAlert,
    permission: 'telemetry.read',
  },
  { label: 'Integrations', to: '/integrations', icon: PlugZap, permission: 'integrations.read' },
  {
    label: 'Directory Sync',
    to: '/directory-sync',
    icon: Network,
    permission: 'integrations.read',
  },
  { label: 'Identities', to: '/identities', icon: UsersRound, permission: 'identities.read' },
  { label: 'Assets', to: '/assets', icon: Building2, permission: 'assets.read' },
  {
    label: 'Windows Endpoints',
    to: '/windows-endpoints',
    icon: Computer,
    permission: 'assets.read',
  },
  {
    label: 'Lab Authorization',
    to: '/lab-authorization',
    icon: ShieldCheck,
    permission: 'integrations.read',
  },
  { label: 'Detection Rules', to: '/detection-rules', icon: BookOpen, permission: 'rules.read' },
  { label: 'Alerts', to: '/alerts', icon: Bell, permission: 'alerts.read' },
  { label: 'Incidents', to: '/incidents', icon: ShieldAlert, permission: 'incidents.read' },
  {
    label: 'Response Simulation',
    to: '/response',
    icon: ShieldCheck,
    permission: 'response.read',
  },
  { label: 'Coverage', to: '/coverage', icon: Target, permission: 'rules.read' },
  {
    label: 'Detection Workbench',
    to: '/detection-workbench',
    icon: Crosshair,
    permission: 'rules.read',
  },
  {
    label: 'Threat Intelligence',
    to: '/threat-intel',
    icon: Fingerprint,
    permission: 'intel.read',
  },
  { label: 'System Health', to: '/system-health', icon: Activity },
  {
    label: 'Administration',
    to: '/administration',
    icon: ShieldCheck,
    permission: 'users.read',
  },
  { label: 'Identity Risk', to: '/identity-risk', icon: ScanFace, permission: 'identities.read' },
  {
    label: 'Correlation Graph',
    to: '/correlation-graph',
    icon: Waypoints,
    permission: 'graph.read',
  },
  {
    label: 'Attack Timeline',
    to: '/attack-timeline',
    icon: Route,
    permission: 'events.read',
  },
  {
    label: 'Privileged Exposure',
    to: '/privileged-identity-exposure',
    icon: Crown,
    permission: 'identities.read',
  },
  { label: 'AI Investigations', to: '/ai-investigations', icon: Sparkles, permission: 'ai.read' },
];
