import React from "react";
import { downloadText } from "../../api/client";

export interface SeriesBarProps {
  title: string;
  unit: string;
  epistemicTag: string;
  data: Array<{ label: string; value: number; color?: string }>;
  threshold?: { value: number; label: string };
}

export const UncertaintyDistributionPlot: React.FC<SeriesBarProps> = ({
  title,
  unit,
  epistemicTag,
  data,
  threshold,
}) => {
  const maxVal = Math.max(...data.map((d) => Math.abs(d.value)), threshold?.value ?? 0, 1e-6);
  const svgRef = React.useRef<SVGSVGElement | null>(null);

  return (
    <div className="card">
      <div className="card-title">
        <span>{title} ({unit})</span>
        <span style={{ display: "flex", gap: 4, alignItems: "center" }}>
          <span className="badge warn">{epistemicTag}</span>
          <button
            type="button"
            onClick={() => {
              const csv = ["label,value,unit", ...data.map((d) => `${d.label},${d.value},${unit}`)].join("\n");
              downloadText(`${title.toLowerCase().replace(/\s+/g, "_")}.csv`, csv, "text/csv");
            }}
          >
            CSV
          </button>
          <button
            type="button"
            onClick={() => {
              if (svgRef.current) {
                downloadText(`${title.toLowerCase().replace(/\s+/g, "_")}.svg`, svgRef.current.outerHTML, "image/svg+xml");
              }
            }}
          >
            SVG
          </button>
        </span>
      </div>
      <svg ref={svgRef} viewBox="0 0 360 130" style={{ width: "100%", height: 130 }}>
        {data.map((d, i) => {
          const bw = Math.max(12, 300 / Math.max(data.length, 1) - 6);
          const x = 36 + i * (bw + 6);
          const h = (Math.abs(d.value) / maxVal) * 85;
          const y = 100 - h;
          return (
            <g key={d.label}>
              <rect x={x} y={y} width={bw} height={h} fill={d.color ?? "var(--accent)"} rx={2}>
                <title>{`${d.label}: ${d.value.toFixed(4)} ${unit}`}</title>
              </rect>
              <text x={x + bw / 2} y={115} fontSize="9" fill="var(--muted)" textAnchor="middle">
                {d.label.slice(0, 8)}
              </text>
              <text x={x + bw / 2} y={Math.max(12, y - 3)} fontSize="9" fill="var(--text)" textAnchor="middle">
                {d.value.toFixed(2)}
              </text>
            </g>
          );
        })}
        {threshold && (
          <>
            <line
              x1={30}
              x2={350}
              y1={100 - (threshold.value / maxVal) * 85}
              y2={100 - (threshold.value / maxVal) * 85}
              stroke="var(--err)"
              strokeDasharray="4 2"
            />
            <text
              x={348}
              y={96 - (threshold.value / maxVal) * 85}
              fontSize="9"
              fill="var(--err)"
              textAnchor="end"
            >
              {threshold.label}
            </text>
          </>
        )}
      </svg>
    </div>
  );
};

export const DirectedNeuralGraph: React.FC<{
  counts: Record<string, number>;
  epistemicTag?: string;
}> = ({ counts, epistemicTag = "ESTABLISHED_V2" }) => {
  const nodes = [
    { id: "ER", x: 55, y: 70, c: "#56B4E9" },
    { id: "EPG", x: 150, y: 40, c: "#0072B2" },
    { id: "PEN_a", x: 245, y: 30, c: "#D55E00" },
    { id: "PEN_b", x: 245, y: 75, c: "#E69F00" },
    { id: "PEG", x: 245, y: 118, c: "#009E73" },
    { id: "Delta7", x: 150, y: 112, c: "#CC79A7" },
  ];
  const edges = [
    ["ER", "EPG"],
    ["EPG", "PEN_a"],
    ["EPG", "PEN_b"],
    ["EPG", "PEG"],
    ["EPG", "Delta7"],
    ["PEN_a", "EPG"],
    ["PEN_b", "EPG"],
    ["Delta7", "EPG"],
  ];
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
  return (
    <div className="card">
      <div className="card-title">
        <span>Compass Circuit Topology (Non-Registered Schematic)</span>
        <span className="badge pass">{epistemicTag}</span>
      </div>
      <svg viewBox="0 0 310 145" style={{ width: "100%", height: 145 }}>
        {edges.map(([a, b]) => (
          <line
            key={`${a}-${b}`}
            x1={byId[a].x}
            y1={byId[a].y}
            x2={byId[b].x}
            y2={byId[b].y}
            stroke="var(--border)"
            strokeWidth={1.5}
          />
        ))}
        {nodes.map((n) => (
          <g key={n.id}>
            <circle cx={n.x} cy={n.y} r={16} fill="var(--surface)" stroke={n.c} strokeWidth={2} />
            <text x={n.x} y={n.y + 3} fontSize="9" fill="var(--text)" textAnchor="middle" fontWeight="600">
              {n.id}
            </text>
            <text x={n.x} y={n.y + 26} fontSize="8" fill="var(--muted)" textAnchor="middle">
              n={counts[n.id] ?? 0}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
};

export const PolarHeadingPlot: React.FC<{
  title: string;
  valuesDeg: number[];
  epistemicTag: string;
}> = ({ title, valuesDeg, epistemicTag }) => {
  const cx = 75;
  const cy = 75;
  const r = 52;
  return (
    <div className="card">
      <div className="card-title">
        <span>{title} (deg)</span>
        <span className="badge pass">{epistemicTag}</span>
      </div>
      <svg viewBox="0 0 150 150" style={{ width: 150, height: 150, display: "block", margin: "0 auto" }}>
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="var(--border)" />
        <circle cx={cx} cy={cy} r={r * 0.5} fill="none" stroke="var(--border)" strokeDasharray="2 2" />
        {valuesDeg.map((deg, idx) => {
          const rad = (deg * Math.PI) / 180;
          const x2 = cx + Math.cos(rad) * r;
          const y2 = cy + Math.sin(rad) * r;
          return <line key={idx} x1={cx} y1={cy} x2={x2} y2={y2} stroke="var(--accent)" strokeWidth={1.5} />;
        })}
      </svg>
    </div>
  );
};

export const ConnectivityMatrixChart: React.FC<{
  labels: string[];
  matrix: number[][];
  title: string;
  unit: string;
}> = ({ labels, matrix, title, unit }) => {
  const maxAbs = Math.max(...matrix.flat().map((v) => Math.abs(v)), 1e-6);
  return (
    <div className="card">
      <div className="card-title">
        <span>{title} ({unit})</span>
        <span className="badge pass">MATRIX</span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: `48px repeat(${labels.length}, 1fr)`, gap: 2, fontSize: 10 }}>
        <div />
        {labels.map((l) => (
          <div key={l} className="mono" style={{ textAlign: "center", color: "var(--muted)" }}>{l}</div>
        ))}
        {matrix.map((row, i) => (
          <React.Fragment key={labels[i]}>
            <div className="mono" style={{ color: "var(--muted)" }}>{labels[i]}</div>
            {row.map((val, j) => {
              const alpha = Math.min(1, Math.abs(val) / maxAbs);
              const bg = val >= 0 ? `rgba(47, 129, 247, ${0.15 + 0.75 * alpha})` : `rgba(210, 153, 34, ${0.15 + 0.75 * alpha})`;
              return (
                <div
                  key={`${i}-${j}`}
                  className="mono"
                  title={`${labels[i]} -> ${labels[j]}: ${val.toFixed(2)} ${unit}`}
                  style={{ background: bg, textAlign: "center", padding: "3px 0", borderRadius: 2 }}
                >
                  {val.toFixed(0)}
                </div>
              );
            })}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
};

export const TimeSeriesPlot: React.FC<{
  title: string;
  unit: string;
  values: number[];
  epistemicTag: string;
  bounds?: [number, number];
}> = ({ title, unit, values, epistemicTag, bounds }) => {
  const maxV = Math.max(...values, bounds?.[1] ?? 0, 1e-6);
  const minV = Math.min(...values, bounds?.[0] ?? 0, 0);
  const span = Math.max(maxV - minV, 1e-6);
  const pts = values
    .map((v, i) => {
      const x = 32 + (i / Math.max(values.length - 1, 1)) * 315;
      const y = 105 - ((v - minV) / span) * 85;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <div className="card">
      <div className="card-title">
        <span>{title} ({unit})</span>
        <span className="badge pass">{epistemicTag}</span>
      </div>
      <svg viewBox="0 0 360 120" style={{ width: "100%", height: 120 }}>
        {bounds &&
          bounds.map((b, idx) => {
            const y = 105 - ((b - minV) / span) * 85;
            return <line key={idx} x1={32} x2={347} y1={y} y2={y} stroke="var(--warn)" strokeDasharray="3 2" />;
          })}
        <polyline fill="none" stroke="var(--accent)" strokeWidth={1.8} points={pts} />
        <text x={32} y={116} fontSize="9" fill="var(--muted)">t=0</text>
        <text x={347} y={116} fontSize="9" fill="var(--muted)" textAnchor="end">t={values.length}</text>
      </svg>
    </div>
  );
};

export const EigenvalueSpectrumPlot: React.FC<{
  lam1: number[];
  lam2: number[];
  unstable: boolean;
}> = ({ lam1, lam2, unstable }) => (
  <div className="card">
    <div className="card-title">
      <span>Jacobian Spectrum |lambda_1| vs |lambda_2|</span>
      <span className={`badge ${unstable ? "err" : "pass"}`}>{unstable ? "|lambda_1| > 1.0 UNSTABLE" : "STABLE"}</span>
    </div>
    <svg viewBox="0 0 360 120" style={{ width: "100%", height: 120 }}>
      <line x1={32} x2={347} y1={25} y2={25} stroke="var(--err)" strokeDasharray="4 2" />
      <text x={345} y={21} fontSize="8" fill="var(--err)" textAnchor="end">|lambda|=1.0</text>
      {lam1.map((l1, i) => {
        const x = 36 + (i / Math.max(lam1.length - 1, 1)) * 305;
        const y1 = 105 - Math.min(1.2, l1) * 80;
        const y2 = 105 - Math.min(1.2, lam2[i] ?? 0) * 80;
        return (
          <g key={i}>
            <circle cx={x} cy={y1} r={3} fill={l1 > 1.0 ? "var(--err)" : "var(--accent)"}>
              <title>{`State ${i}: |lam1|=${l1.toFixed(4)}`}</title>
            </circle>
            <circle cx={x} cy={y2} r={2.5} fill="var(--pass)">
              <title>{`State ${i}: |lam2|=${(lam2[i] ?? 0).toFixed(4)}`}</title>
            </circle>
          </g>
        );
      })}
    </svg>
  </div>
);

export const ActivityHeatmap: React.FC<{
  title: string;
  matrix: number[][]; // steps x neurons
  epistemicTag: string;
}> = ({ title, matrix, epistemicTag }) => {
  const maxV = Math.max(...matrix.flat(), 1e-6);
  const steps = matrix.length;
  const cols = matrix[0]?.length ?? 0;
  return (
    <div className="card">
      <div className="card-title">
        <span>{title} ({steps} steps x {cols} EPG)</span>
        <span className="badge pass">{epistemicTag} · SIMULATED</span>
      </div>
      <svg viewBox="0 0 360 90" style={{ width: "100%", height: 90 }}>
        {matrix.map((row, t) =>
          row.slice(0, 48).map((val, j) => {
            const norm = val / maxV;
            const x = (t / Math.max(steps, 1)) * 360;
            const y = (j / Math.max(Math.min(cols, 48), 1)) * 90;
            return (
              <rect
                key={`${t}-${j}`}
                x={x}
                y={y}
                width={Math.max(1, 360 / steps)}
                height={Math.max(1, 90 / Math.min(cols, 48))}
                fill={`rgb(${Math.round(68 + norm * 185)}, ${Math.round(1 + norm * 220)}, ${Math.round(84 + (1 - norm) * 90)})`}
              />
            );
          }),
        )}
      </svg>
    </div>
  );
};
