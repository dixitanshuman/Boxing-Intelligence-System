/** Shapes used across the site. Shell and the sign-in page place this once. */
export const Shapes = () => (
  <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden>
    <symbol id="glove" viewBox="0 0 64 64">
      <path d="M17 46C13 34 14 17 26 10C38 3 56 7 60 21C63 33 57 46 44 49C36 51 27 51 20 49Z" fill="currentColor" />
      <path d="M21 38C15 25 25 14 36 17C46 20 45 33 35 35C29 36 26 36 24 41Z" fill="#0003" stroke="#0006" strokeWidth="2" strokeLinejoin="round" />
      <path d="M49 14C54 17 56 22 55.5 27" fill="none" stroke="#fff9" strokeWidth="3" strokeLinecap="round" />
      <rect x="3" y="26" width="15" height="25" rx="4" transform="rotate(-6 10 38)" fill="#fff" stroke="#0002" />
      <path d="M5 33l12-1M5.500 39l12-1M6 45l12-1" stroke="#0006" strokeWidth="2" />
    </symbol>
  </svg>
);
export const Glove = ({ className }: { className?: string }) => <svg className={`glove ${className ?? ""}`} viewBox="0 0 64 64" aria-hidden><use href="#glove" /></svg>;

const CROWD = Array.from({ length: 46 }, (_, i) => ({ x: 8 + i * 26.5, y: 222 + ((i * 37) % 17), r: 13 + ((i * 53) % 6) }));
const ROPES = [["var(--rope-r)", 168, 74], ["var(--rope-w)", 198, 178], ["var(--rope-b)", 228, 282]] as const;

/** A boxing ring seen from the front, stretched to whatever space it is given. */
export const RingScene = () => (
  <svg className="scene" viewBox="0 0 1200 460" preserveAspectRatio="none" aria-hidden>
    <g className="beams"><path d="M250 0h60L820 440H160Z" /><path d="M890 0h60L1050 440H380Z" /><path d="M585 0h30L900 440H300Z" /></g>
    <g className="crowd">{CROWD.map((c) => <g key={c.x}><circle cx={c.x} cy={c.y} r={c.r} /><rect x={c.x - 20} y={c.y + 12} width="40" height="60" rx="14" /></g>)}</g>
    <path d="M300 262H900L1140 432H60Z" fill="var(--mat)" /><path d="M60 432H1140V460H60Z" fill="var(--apron)" />
    <path d="M470 262H730L790 432H410Z" fill="var(--mat-2)" />
    {[300, 900].map((x) => <rect key={x} x={x - 5} y="150" width="10" height="114" rx="3" fill="var(--rope-w)" />)}
    <g className="ropes-3d" fill="none" strokeWidth="5">
      {ROPES.map(([color, back, front]) => <path key={back} d={`M60 ${front}L300 ${back}H900L1140 ${front}`} stroke={color} vectorEffect="non-scaling-stroke" />)}
    </g>
    <rect x="46" y="40" width="28" height="420" rx="6" fill="var(--corner-r)" /><rect x="1126" y="40" width="28" height="420" rx="6" fill="var(--corner-b)" />
    {ROPES.map(([, , front]) => <g key={front} fill="#fff" fillOpacity=".85"><rect x="44" y={front - 7} width="32" height="14" rx="4" /><rect x="1124" y={front - 7} width="32" height="14" rx="4" /></g>)}
  </svg>
);
