import type { DemoSeverity } from '@/data/demoData';

export interface ThreatNetworkNode {
  id: string;
  label: string;
  kind: 'identity' | 'endpoint' | 'alert';
  severity?: DemoSeverity;
  x: number;
  y: number;
}

export interface ThreatNetworkEdge {
  id: string;
  source: string;
  target: string;
  label: string;
}

interface ThreatNetworkProps {
  nodes: ThreatNetworkNode[];
  edges: ThreatNetworkEdge[];
  label: string;
}

const nodeColors: Record<ThreatNetworkNode['kind'], string> = {
  identity: 'var(--network-cyan)',
  endpoint: 'var(--network-blue)',
  alert: 'var(--network-amber)',
};

function severityColor(severity?: DemoSeverity): string {
  switch (severity) {
    case 'critical':
      return 'var(--severity-critical)';
    case 'high':
      return 'var(--severity-high)';
    case 'medium':
      return 'var(--severity-medium)';
    case 'low':
      return 'var(--severity-low)';
    default:
      return nodeColors.alert;
  }
}

export function ThreatNetwork({ nodes, edges, label }: ThreatNetworkProps) {
  const positions = new Map(nodes.map((node) => [node.id, node]));

  return (
    <svg viewBox="0 0 640 340" className="h-72 w-full" role="img" aria-label={label}>
      {edges.map((edge) => {
        const source = positions.get(edge.source);
        const target = positions.get(edge.target);
        if (!source || !target) return null;
        return (
          <line
            key={edge.id}
            className="network-link"
            x1={source.x}
            y1={source.y}
            x2={target.x}
            y2={target.y}
            strokeWidth="1.5"
          >
            <title>{edge.label}</title>
          </line>
        );
      })}
      {nodes.map((node) => {
        const color = node.kind === 'alert' ? severityColor(node.severity) : nodeColors[node.kind];
        return (
          <g key={node.id} className="network-node">
            <title>{`${node.label} · ${node.kind}`}</title>
            <circle cx={node.x} cy={node.y} r="15" fill={color} opacity="0.14" />
            <circle cx={node.x} cy={node.y} r="7" fill={color} />
            <text
              x={node.x}
              y={node.y + 26}
              textAnchor="middle"
              fontSize="10"
              fill="var(--app-text)"
            >
              {node.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
