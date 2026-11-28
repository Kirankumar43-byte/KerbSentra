export function HeroDefenseVisual() {
  const nodes = [
    { id: 'identity', label: 'Identity', x: 92, y: 118, color: 'var(--network-cyan)' },
    { id: 'endpoint', label: 'Endpoint', x: 188, y: 70, color: 'var(--network-blue)' },
    { id: 'telemetry', label: 'Telemetry', x: 170, y: 250, color: 'var(--network-green)' },
    {
      id: 'detection',
      label: 'Threat Detection',
      x: 310,
      y: 285,
      color: 'var(--network-attention)',
    },
    { id: 'correlation', label: 'Correlation', x: 332, y: 132, color: 'var(--network-cyan)' },
    { id: 'investigation', label: 'Investigation', x: 470, y: 238, color: 'var(--brand-violet)' },
    { id: 'response', label: 'Response', x: 505, y: 102, color: 'var(--network-blue)' },
  ];

  return (
    <div className="glass-panel relative min-h-[420px] overflow-hidden rounded-2xl">
      <div className="hero-grid absolute inset-0" aria-hidden="true" />
      <div className="hero-glow absolute inset-0" aria-hidden="true" />
      <div
        className="cyber-radar absolute left-1/2 top-1/2 h-[520px] w-[520px] -translate-x-1/2 -translate-y-1/2 rounded-full opacity-60"
        aria-hidden="true"
      />
      <div
        className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,transparent_30%,rgb(5_9_20/0.35)_75%)]"
        aria-hidden="true"
      />

      <svg
        viewBox="0 0 620 380"
        className="relative h-full w-full"
        role="img"
        aria-label="Animated identity-centered cyber defence network showing telemetry, detection, correlation, investigation, and response"
      >
        <defs>
          <linearGradient id="heroLink" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="var(--network-cyan)" stopOpacity="0.1" />
            <stop offset="50%" stopColor="var(--network-cyan)" stopOpacity="0.9" />
            <stop offset="100%" stopColor="var(--network-blue)" stopOpacity="0.1" />
          </linearGradient>
        </defs>

        <g stroke="url(#heroLink)" strokeWidth="1.2" fill="none">
          <path className="network-link" d="M92 118 L188 70 L332 132 L505 102" />
          <path className="network-link" d="M92 118 L170 250 L310 285 L470 238 L505 102" />
          <path className="network-link" d="M188 70 L170 250 L332 132 L310 285 L332 132" />
          <path className="network-link" d="M332 132 L470 238" />
        </g>

        {[
          [120, 120],
          [540, 70],
          [560, 300],
          [70, 320],
          [260, 40],
          [420, 340],
        ].map(([x, y], i) => (
          <circle
            key={`${x}-${y}`}
            cx={x}
            cy={y}
            r={i % 2 === 0 ? 2 : 1.5}
            fill="var(--network-cyan)"
            opacity="0.55"
          >
            <animate
              attributeName="opacity"
              values="0.15;0.8;0.15"
              dur={`${4 + i}s`}
              repeatCount="indefinite"
            />
          </circle>
        ))}

        {nodes.map((node, index) => (
          <g key={node.id} className="network-node" style={{ animationDelay: `${index * 0.45}s` }}>
            <circle cx={node.x} cy={node.y} r="18" fill={node.color} opacity="0.08" />
            <circle
              cx={node.x}
              cy={node.y}
              r="22"
              className={node.id === 'detection' ? 'pulse-ring' : undefined}
              fill="none"
              stroke={node.color}
              strokeOpacity={node.id === 'detection' ? '0.55' : '0.22'}
            />
            <circle cx={node.x} cy={node.y} r="7" fill={node.color} />
            <text
              x={node.x}
              y={node.y + 30}
              textAnchor="middle"
              fill="var(--network-label)"
              fontSize="11"
              fontFamily="Inter, sans-serif"
            >
              {node.label}
            </text>
          </g>
        ))}

        <g transform="translate(276 154)">
          <circle cx="34" cy="34" r="44" fill="var(--brand-cyan)" opacity="0.08" />
          <circle cx="34" cy="34" r="52" fill="none" stroke="var(--brand-cyan)" opacity="0.18" />
          <path
            d="M34 2 66 14v26c0 21-13 35-32 42C15 75 2 61 2 40V14L34 2Z"
            fill="var(--sidebar)"
            stroke="var(--network-cyan)"
            strokeWidth="2.2"
          />
          <path
            d="M34 14 55 22v17c0 14-8 23-21 28-13-5-21-14-21-28V22l21-8Z"
            fill="var(--brand-cyan)"
            opacity="0.12"
          />
          <path
            d="m23 38 8 9 17-18"
            fill="none"
            stroke="var(--accent-300)"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </g>

        <g>
          <rect
            x="404"
            y="34"
            width="180"
            height="54"
            rx="12"
            fill="var(--sidebar)"
            stroke="var(--panel-border)"
          />
          <circle cx="426" cy="61" r="5" fill="var(--network-attention)">
            <animate attributeName="opacity" values="1;0.2;1" dur="2.2s" repeatCount="indefinite" />
          </circle>
          <text x="440" y="56" fill="var(--slate-100)" fontSize="11" fontFamily="Inter, sans-serif">
            Threat signal correlated
          </text>
          <text
            x="440"
            y="72"
            fill="var(--network-label)"
            fontSize="10"
            fontFamily="Inter, sans-serif"
          >
            Synthetic SOC preview
          </text>
        </g>
      </svg>

      <div className="absolute bottom-4 left-4 rounded-md border border-ink-700/80 bg-ink-950/80 px-3 py-2 font-mono text-[10px] tracking-widest text-slate-500 uppercase backdrop-blur">
        Synthetic network view · not live telemetry
      </div>
    </div>
  );
}
