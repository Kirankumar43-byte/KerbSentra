export function SecurityNetworkVisual() {
  return (
    <div className="relative min-h-[360px] overflow-hidden rounded-2xl border border-ink-700/70 bg-ink-950/60">
      <div className="hero-grid absolute inset-0" aria-hidden="true" />
      <div className="hero-glow absolute inset-0" aria-hidden="true" />
      <svg
        viewBox="0 0 640 420"
        className="relative h-full w-full"
        role="img"
        aria-label="Animated security network with identity nodes, threat detection, and a protected shield"
      >
        <g stroke="var(--network-line)" strokeWidth="1">
          <path className="network-link" d="M100 120 L230 90 L360 140 L500 100" fill="none" />
          <path className="network-link" d="M90 270 L220 230 L370 280 L540 240" fill="none" />
          <path className="network-link" d="M230 90 L220 230 L100 120" fill="none" />
          <path className="network-link" d="M360 140 L370 280 L540 240 L500 100" fill="none" />
          <path className="network-link" d="M220 230 L360 140" fill="none" />
        </g>

        <g className="network-node">
          <circle cx="100" cy="120" r="8" fill="var(--network-cyan)" />
          <circle
            cx="100"
            cy="120"
            r="16"
            fill="none"
            stroke="var(--network-cyan)"
            strokeOpacity="0.3"
          />
          <text x="82" y="150" fill="var(--network-label)" fontSize="11">
            identity
          </text>
        </g>
        <g className="network-node" style={{ animationDelay: '1s' }}>
          <circle cx="230" cy="90" r="10" fill="var(--network-blue)" />
          <circle
            cx="230"
            cy="90"
            r="18"
            fill="none"
            stroke="var(--network-blue)"
            strokeOpacity="0.28"
          />
          <text x="210" y="66" fill="var(--network-label)" fontSize="11">
            endpoint
          </text>
        </g>
        <g className="network-node" style={{ animationDelay: '2s' }}>
          <circle cx="360" cy="140" r="9" fill="var(--network-cyan)" />
          <circle
            cx="360"
            cy="140"
            r="17"
            fill="none"
            stroke="var(--network-cyan)"
            strokeOpacity="0.3"
          />
          <text x="342" y="168" fill="var(--network-label)" fontSize="11">
            correlation
          </text>
        </g>
        <g className="network-node" style={{ animationDelay: '3s' }}>
          <circle cx="220" cy="230" r="8" fill="var(--network-green)" />
          <text x="198" y="258" fill="var(--network-label)" fontSize="11">
            telemetry
          </text>
        </g>
        <g className="network-node" style={{ animationDelay: '1.5s' }}>
          <circle cx="370" cy="280" r="8" fill="var(--network-amber)" />
          <circle
            cx="370"
            cy="280"
            r="22"
            className="pulse-ring"
            fill="none"
            stroke="var(--network-amber)"
          />
          <text x="350" y="309" fill="var(--network-attention)" fontSize="11">
            threat signal
          </text>
        </g>
        <g className="network-node" style={{ animationDelay: '2.5s' }}>
          <circle cx="540" cy="240" r="8" fill="var(--network-blue)" />
          <text x="520" y="268" fill="var(--network-label)" fontSize="11">
            investigation
          </text>
        </g>
        <g className="network-node" style={{ animationDelay: '0.5s' }}>
          <circle cx="500" cy="100" r="8" fill="var(--network-cyan)" />
          <text x="480" y="78" fill="var(--network-label)" fontSize="11">
            response
          </text>
        </g>

        <g transform="translate(286 178)">
          <path
            d="M34 3 64 14v25c0 19-12 32-30 39C16 71 4 58 4 39V14L34 3Z"
            fill="var(--sidebar)"
            stroke="var(--network-cyan)"
            strokeWidth="2"
          />
          <path
            d="m23 37 8 9 17-18"
            fill="none"
            stroke="var(--accent-300)"
            strokeWidth="4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </g>
      </svg>
      <div className="absolute right-4 bottom-4 rounded-md border border-ink-700 bg-ink-950/85 px-3 py-2 font-mono text-[10px] tracking-widest text-slate-500 uppercase">
        synthetic network view
      </div>
    </div>
  );
}
