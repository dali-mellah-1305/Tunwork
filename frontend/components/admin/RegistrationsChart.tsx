"use client";

import { useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { RegistrationPoint } from "@/types/admin";
import styles from "./RegistrationsChart.module.css";

const WIDTH = 640;
const HEIGHT = 240;
const PADDING = { top: 16, right: 16, bottom: 28, left: 32 };
const PLOT_WIDTH = WIDTH - PADDING.left - PADDING.right;
const PLOT_HEIGHT = HEIGHT - PADDING.top - PADDING.bottom;

interface RegistrationsChartProps {
  points: RegistrationPoint[];
}

// Arrondit le plafond de l'axe Y a une valeur "ronde" (1/2/5 x 10^n), comme
// des graduations 0 / 1 000 / 2 000 : jamais le maximum brut des donnees.
function niceMax(rawMax: number): number {
  if (rawMax <= 0) return 4;
  const magnitude = 10 ** Math.floor(Math.log10(rawMax));
  const normalized = rawMax / magnitude;
  const step = normalized <= 1 ? 1 : normalized <= 2 ? 2 : normalized <= 5 ? 5 : 10;
  return step * magnitude;
}

function parseIsoDate(iso: string): Date {
  return new Date(`${iso}T00:00:00`);
}

function formatShortDate(iso: string): string {
  return parseIsoDate(iso).toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit" });
}

function formatFullDate(iso: string): string {
  return parseIsoDate(iso).toLocaleDateString("fr-FR", { weekday: "long", day: "2-digit", month: "long", year: "numeric" });
}

export function RegistrationsChart({ points }: RegistrationsChartProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [showTable, setShowTable] = useState(false);

  const maxCount = useMemo(() => niceMax(Math.max(0, ...points.map((point) => point.count))), [points]);

  function xFor(index: number): number {
    return points.length <= 1 ? PADDING.left : PADDING.left + (index / (points.length - 1)) * PLOT_WIDTH;
  }

  function yFor(count: number): number {
    return PADDING.top + PLOT_HEIGHT - (count / maxCount) * PLOT_HEIGHT;
  }

  const linePath = points
    .map((point, index) => `${index === 0 ? "M" : "L"}${xFor(index).toFixed(2)},${yFor(point.count).toFixed(2)}`)
    .join(" ");

  const baseline = PADDING.top + PLOT_HEIGHT;
  const areaPath =
    points.length > 0
      ? `${linePath} L${xFor(points.length - 1).toFixed(2)},${baseline} L${xFor(0).toFixed(2)},${baseline} Z`
      : "";

  // ~6 etiquettes reparties uniformement : jamais une par jour (illisible des 15+ points).
  const labelStep = Math.max(1, Math.ceil(points.length / 6));
  const xLabels = points
    .map((point, index) => ({ index, label: formatShortDate(point.date) }))
    .filter(({ index }) => index % labelStep === 0 || index === points.length - 1);

  const yTicks = [0, maxCount / 2, maxCount];

  function nearestIndexFromClientX(clientX: number): number | null {
    const svg = svgRef.current;
    if (!svg || points.length === 0) return null;
    const rect = svg.getBoundingClientRect();
    const localX = ((clientX - rect.left) / rect.width) * WIDTH;
    let nearest = 0;
    let nearestDistance = Infinity;
    points.forEach((_, index) => {
      const distance = Math.abs(xFor(index) - localX);
      if (distance < nearestDistance) {
        nearestDistance = distance;
        nearest = index;
      }
    });
    return nearest;
  }

  function handlePointerMove(event: PointerEvent<SVGSVGElement>) {
    setHoverIndex(nearestIndexFromClientX(event.clientX));
  }

  function handleKeyDown(event: KeyboardEvent<SVGSVGElement>) {
    if (points.length === 0) return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      setHoverIndex((current) => Math.min(points.length - 1, (current ?? -1) + 1));
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      setHoverIndex((current) => Math.max(0, (current ?? points.length) - 1));
    } else if (event.key === "Escape") {
      setHoverIndex(null);
    }
  }

  const lastPoint = points[points.length - 1];
  const hovered = hoverIndex !== null ? points[hoverIndex] : null;

  return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2 className={styles.title}>Nouveaux inscrits</h2>
        <button type="button" className={styles.tableToggle} onClick={() => setShowTable((current) => !current)}>
          {showTable ? "Voir le graphique" : "Voir en tableau"}
        </button>
      </div>

      {points.length === 0 ? (
        <p className={styles.empty}>Aucune inscription sur cette période.</p>
      ) : showTable ? (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Date</th>
                <th>Inscriptions</th>
              </tr>
            </thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.date}>
                  <td>{formatFullDate(point.date)}</td>
                  <td>{point.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className={styles.svgWrap}>
          <svg
            ref={svgRef}
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            className={styles.svg}
            role="img"
            tabIndex={0}
            aria-label={`Nombre d'inscriptions par jour, du ${formatFullDate(points[0].date)} au ${formatFullDate(lastPoint.date)}. Dernier jour : ${lastPoint.count}.`}
            onPointerMove={handlePointerMove}
            onPointerLeave={() => setHoverIndex(null)}
            onKeyDown={handleKeyDown}
            onBlur={() => setHoverIndex(null)}
          >
            {yTicks.map((tick) => (
              <g key={tick}>
                <line x1={PADDING.left} x2={WIDTH - PADDING.right} y1={yFor(tick)} y2={yFor(tick)} className={styles.gridline} />
                <text x={PADDING.left - 8} y={yFor(tick)} className={styles.axisLabel} textAnchor="end" dominantBaseline="middle">
                  {Math.round(tick)}
                </text>
              </g>
            ))}

            {xLabels.map(({ index, label }) => (
              <text key={index} x={xFor(index)} y={HEIGHT - PADDING.bottom + 18} className={styles.axisLabel} textAnchor="middle">
                {label}
              </text>
            ))}

            <path d={areaPath} className={styles.area} />
            <path d={linePath} className={styles.line} />

            {/* Marqueur de fin, direct-label : la valeur la plus recente est celle qui compte. */}
            <circle cx={xFor(points.length - 1)} cy={yFor(lastPoint.count)} r={4} className={styles.endDot} />
            <text x={xFor(points.length - 1)} y={yFor(lastPoint.count) - 10} textAnchor="end" className={styles.endLabel}>
              {lastPoint.count}
            </text>

            {hoverIndex !== null ? (
              <>
                <line
                  x1={xFor(hoverIndex)}
                  x2={xFor(hoverIndex)}
                  y1={PADDING.top}
                  y2={baseline}
                  className={styles.crosshair}
                />
                <circle cx={xFor(hoverIndex)} cy={yFor(points[hoverIndex].count)} r={5} className={styles.hoverDot} />
              </>
            ) : null}
          </svg>

          {hovered && hoverIndex !== null ? (
            <div
              className={styles.tooltip}
              style={{ left: `${(xFor(hoverIndex) / WIDTH) * 100}%`, top: `${(yFor(hovered.count) / HEIGHT) * 100}%` }}
            >
              <span className={styles.tooltipValue}>{hovered.count}</span>
              <span className={styles.tooltipLabel}>{formatFullDate(hovered.date)}</span>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
