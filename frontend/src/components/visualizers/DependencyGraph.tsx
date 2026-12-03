import type { DependencyEdge, DependencyResult } from "../../types";

const EDGE_COLORS: Record<DependencyEdge["type"], string> = {
  RAW: "#e53935",
  WAR: "#fb8c00",
  WAW: "#8e24aa",
};

const NODE_X_STEP = 170;
const NODE_Y = 130;
const NODE_R = 30;

function uniqueArrays(accesses: DependencyResult["accesses"]): string[] {
  const seen: string[] = [];
  for (const a of accesses) {
    if (!seen.includes(a.array)) seen.push(a.array);
  }
  return seen;
}

export default function DependencyGraph({ result }: { result: DependencyResult }) {
  const arrays = uniqueArrays(result.accesses);
  const position = new Map(arrays.map((name, i) => [name, i]));
  const width = Math.max(arrays.length * NODE_X_STEP, 320);

  const marker = (type: DependencyEdge["type"]) => `marker-${type}`;

  return (
    <div className="dep-graph">
      {arrays.length === 0 ? (
        <p className="dep-empty">未提取到数组访问。</p>
      ) : (
        <svg width="100%" viewBox={`0 0 ${width} 220`} style={{ maxHeight: 220 }}>
          <defs>
            {(Object.keys(EDGE_COLORS) as DependencyEdge["type"][]).map((t) => (
              <marker
                key={t}
                id={marker(t)}
                viewBox="0 0 10 10"
                refX="9"
                refY="5"
                markerWidth="7"
                markerHeight="7"
                orient="auto-start-reverse"
              >
                <path d="M 0 0 L 10 5 L 0 10 z" fill={EDGE_COLORS[t]} />
              </marker>
            ))}
          </defs>

          {result.edges.length === 0 && (
            <text
              x={width / 2}
              y={200}
              textAnchor="middle"
              fontSize="13"
              fill="#2e7d32"
            >
              无循环携带依赖
            </text>
          )}

          {arrays.map((name) => {
            const cx = 90 + position.get(name)! * NODE_X_STEP;
            return (
              <g key={name}>
                <circle cx={cx} cy={NODE_Y} r={NODE_R} fill="#eceff1" stroke="#546e7a" />
                <text
                  x={cx}
                  y={NODE_Y + 4}
                  textAnchor="middle"
                  fontSize="16"
                  fontFamily="monospace"
                  fill="#263238"
                >
                  {name}
                </text>
              </g>
            );
          })}

          {result.edges.map((edge, i) => {
            const srcIdx = position.get(edge.source.split("[")[0]);
            const tgtIdx = position.get(edge.target.split("[")[0]);
            if (srcIdx === undefined || tgtIdx === undefined) return null;
            const x1 = 90 + srcIdx * NODE_X_STEP;
            const x2 = 90 + tgtIdx * NODE_X_STEP;
            const color = EDGE_COLORS[edge.type];
            const selfLoop = srcIdx === tgtIdx;
            const label = `${edge.type} d=${edge.distance}`;

            let path: string;
            let lx: number;
            let ly: number;
            if (selfLoop) {
              path = `M ${x1 - NODE_R} ${NODE_Y} C ${x1 - 55} ${NODE_Y - 70}, ${x1 + 55} ${NODE_Y - 70}, ${x1 + NODE_R} ${NODE_Y}`;
              lx = x1;
              ly = NODE_Y - 78;
            } else {
              const bend = -55 - (i % 3) * 18;
              path = `M ${x1} ${NODE_Y - NODE_R} C ${x1} ${NODE_Y + bend}, ${x2} ${NODE_Y + bend}, ${x2} ${NODE_Y - NODE_R}`;
              lx = (x1 + x2) / 2;
              ly = NODE_Y + bend - 8;
            }

            return (
              <g key={i}>
                <path
                  d={path}
                  fill="none"
                  stroke={color}
                  strokeWidth="2"
                  markerEnd={`url(#${marker(edge.type)})`}
                />
                <text x={lx} y={ly} textAnchor="middle" fontSize="12" fill={color}>
                  {label}
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
