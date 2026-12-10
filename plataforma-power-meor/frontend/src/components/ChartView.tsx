/* Gráfica nativa en SVG con reglas de marca: tipografía del juego de fuentes,
   cuadrícula en gris claro, navy como primera serie y amarillo como acento.
   La exportación PPTX (Parte 5) produce gráficas nativas con los mismos datos. */
import { fontStack, type Theme } from "../brand/BrandContext";
import { formatter, niceScale, SERIES_PALETTE, SERIES_PALETTE_DARK } from "../editor/chartOps";
import type { ChartElement } from "../model/document";

type C = (ref: string | null | undefined, fb?: string) => string;

function lum(hex: string) {
  const h = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function ChartView({ el, theme, fontSetId, c, dark }: { el: ChartElement; theme: Theme | null; fontSetId: string; c: C; dark: boolean }) {
  const font = fontStack(theme?.fontSets[fontSetId]?.body);
  const fs = Math.max(9, Math.min(26, Math.min(el.width, el.height) / 24));
  const fmt = formatter(el.numberFormat || "#,##0");
  const text = dark ? c("token:gray-300") : c("token:gray-700");
  const strong = dark ? c("token:white") : c("token:navy");
  const gridColor = dark ? "rgba(255,255,255,.14)" : c("token:gray-200");
  const axisColor = dark ? "rgba(255,255,255,.35)" : c("token:gray-300");
  const palette = dark ? SERIES_PALETTE_DARK : SERIES_PALETTE;
  const seriesColor = (i: number) => c(el.series[i]?.color ?? palette[i % palette.length]);
  const pie = el.chartType === "pie" || el.chartType === "doughnut";
  const horizontal = el.chartType === "bar";
  const legendItems = pie ? el.categories.map((n, i) => ({ name: n, color: c(palette[i % palette.length]) })) : el.series.map((s, i) => ({ name: s.name, color: seriesColor(i) }));

  // Leyenda arriba, en línea.
  const legendH = el.showLegend ? fs * 2.2 : fs * 0.4;
  let lx = el.x;
  const legend = el.showLegend
    ? legendItems.map((it, i) => {
        const x = lx;
        lx += fs * 1.6 + it.name.length * fs * 0.55 + fs * 1.4;
        return (
          <g key={i}>
            <rect x={x} y={el.y + fs * 0.35} width={fs * 0.9} height={fs * 0.9} fill={it.color} />
            <text x={x + fs * 1.3} y={el.y + fs * 1.15} fontSize={fs} fill={text}>{it.name}</text>
          </g>
        );
      })
    : null;

  const top = el.y + legendH;
  const bottomPad = fs * 2.2 + ((horizontal ? el.valueAxisTitle : el.categoryAxisTitle) ? fs * 1.8 : 0);
  const bottom = el.y + el.height - bottomPad;

  if (pie) {
    const vals = el.series[0]?.values.map((v) => Math.max(0, v ?? 0)) ?? [];
    const total = vals.reduce((a, b) => a + b, 0) || 1;
    const cx = el.x + el.width / 2;
    const cy = (top + el.y + el.height) / 2;
    const r = Math.max(10, Math.min(el.width, el.y + el.height - top) / 2 - fs * 0.5);
    const inner = el.chartType === "doughnut" ? r * 0.58 : 0;
    let a0 = -Math.PI / 2;
    return (
      <g fontFamily={font}>
        {legend}
        {vals.map((v, i) => {
          const frac = v / total;
          const a1 = a0 + frac * Math.PI * 2;
          const large = a1 - a0 > Math.PI ? 1 : 0;
          const p = (a: number, rad: number) => `${cx + rad * Math.cos(a)} ${cy + rad * Math.sin(a)}`;
          const d = inner
            ? `M${p(a0, r)}A${r} ${r} 0 ${large} 1 ${p(a1, r)}L${p(a1, inner)}A${inner} ${inner} 0 ${large} 0 ${p(a0, inner)}Z`
            : `M${cx} ${cy}L${p(a0, r)}A${r} ${r} 0 ${large} 1 ${p(a1, r)}Z`;
          const mid = (a0 + a1) / 2;
          const lr = inner ? (r + inner) / 2 : r * 0.64;
          const color = c(palette[i % palette.length]);
          const labelColor = lum(color) < 0.45 ? "#FFFFFF" : c("token:navy");
          a0 = a1;
          return (
            <g key={i}>
              <path d={frac >= 0.9999 ? `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0` : d} fill={color} stroke={dark ? c("token:navy") : "#FFFFFF"} strokeWidth={Math.max(1, fs / 8)} />
              {el.showDataLabels && frac > 0.05 && (
                <text x={cx + lr * Math.cos(mid)} y={cy + lr * Math.sin(mid) + fs * 0.35} textAnchor="middle" fontSize={fs} fontWeight={700} fill={labelColor}>
                  {fmt(v)}
                </text>
              )}
            </g>
          );
        })}
      </g>
    );
  }

  const stacked = el.chartType === "stacked-column";
  const n = Math.max(1, el.categories.length);
  const sums = el.categories.map((_, i) => el.series.reduce((a, s) => a + Math.max(0, s.values[i] ?? 0), 0));
  const all = el.series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  const minV = Math.min(0, ...all);
  const maxV = stacked ? Math.max(0, ...sums) : Math.max(0, ...all);
  const sc = niceScale(minV, maxV === minV ? minV + 1 : maxV);
  const ticks: number[] = [];
  for (let t = sc.min; t <= sc.max + sc.step / 2; t += sc.step) ticks.push(Number(t.toFixed(10)));
  const tickLabelW = Math.max(...ticks.map((t) => fmt(t).length)) * fs * 0.58;
  const catLabelW = Math.min(el.width * 0.3, Math.max(...el.categories.map((s) => s.length), 1) * fs * 0.58);

  const left = el.x + (horizontal ? catLabelW + fs * 0.8 : tickLabelW + fs * 0.8) + (el.valueAxisTitle && !horizontal ? fs * 1.6 : 0);
  const right = el.x + el.width - fs * 0.5;
  const pw = Math.max(10, right - left);
  const ph = Math.max(10, bottom - top);
  const vpos = (v: number) => (horizontal ? left + ((v - sc.min) / (sc.max - sc.min)) * pw : bottom - ((v - sc.min) / (sc.max - sc.min)) * ph);
  const band = (horizontal ? ph : pw) / n;
  const zero = vpos(0);

  const gridLines = ticks.map((t, i) =>
    horizontal ? (
      <g key={i}>
        <line x1={vpos(t)} y1={top} x2={vpos(t)} y2={bottom} stroke={t === 0 ? axisColor : gridColor} strokeWidth={1} />
        <text x={vpos(t)} y={bottom + fs * 1.4} textAnchor="middle" fontSize={fs * 0.9} fill={text}>{fmt(t)}</text>
      </g>
    ) : (
      <g key={i}>
        <line x1={left} y1={vpos(t)} x2={right} y2={vpos(t)} stroke={t === 0 ? axisColor : gridColor} strokeWidth={1} />
        <text x={left - fs * 0.5} y={vpos(t) + fs * 0.32} textAnchor="end" fontSize={fs * 0.9} fill={text}>{fmt(t)}</text>
      </g>
    ),
  );

  const catLabels = el.categories.map((cat, i) =>
    horizontal ? (
      <text key={i} x={left - fs * 0.5} y={top + band * (i + 0.5) + fs * 0.32} textAnchor="end" fontSize={fs} fill={text}>{cat}</text>
    ) : (
      <text key={i} x={left + band * (i + 0.5)} y={bottom + fs * 1.4} textAnchor="middle" fontSize={fs} fill={text}>{cat}</text>
    ),
  );

  const marks: JSX.Element[] = [];
  const labels: JSX.Element[] = [];
  if (el.chartType === "line") {
    el.series.forEach((s, si) => {
      const pts = s.values.map((v, i) => (v === null ? null : [left + band * (i + 0.5), vpos(v)] as const));
      const segs = pts.filter(Boolean).map((p) => p!.join(",")).join(" ");
      marks.push(<polyline key={`l${si}`} points={segs} fill="none" stroke={seriesColor(si)} strokeWidth={Math.max(2, fs / 6)} strokeLinejoin="round" strokeLinecap="round" />);
      pts.forEach((p, i) => {
        if (!p) return;
        marks.push(<circle key={`m${si}-${i}`} cx={p[0]} cy={p[1]} r={Math.max(3, fs / 4)} fill={dark ? c("token:navy") : "#FFFFFF"} stroke={seriesColor(si)} strokeWidth={Math.max(2, fs / 7)} />);
        if (el.showDataLabels) labels.push(<text key={`t${si}-${i}`} x={p[0]} y={p[1] - fs * 0.7} textAnchor="middle" fontSize={fs * 0.9} fontWeight={700} fill={strong}>{fmt(s.values[i]!)}</text>);
      });
    });
  } else if (stacked) {
    const bw = band * 0.56;
    el.categories.forEach((_, i) => {
      let acc = 0;
      el.series.forEach((s, si) => {
        const v = Math.max(0, s.values[i] ?? 0);
        const y1 = vpos(acc + v);
        const y0 = vpos(acc);
        acc += v;
        const x = left + band * i + (band - bw) / 2;
        marks.push(<rect key={`s${si}-${i}`} x={x} y={y1} width={bw} height={Math.max(0, y0 - y1)} fill={seriesColor(si)} />);
        if (el.showDataLabels && y0 - y1 > fs * 1.3) {
          const col = seriesColor(si);
          labels.push(<text key={`t${si}-${i}`} x={x + bw / 2} y={(y0 + y1) / 2 + fs * 0.32} textAnchor="middle" fontSize={fs * 0.85} fontWeight={700} fill={lum(col) < 0.45 ? "#FFFFFF" : c("token:navy")}>{fmt(v)}</text>);
        }
      });
      if (el.showDataLabels) labels.push(<text key={`sum${i}`} x={left + band * (i + 0.5)} y={vpos(acc) - fs * 0.5} textAnchor="middle" fontSize={fs * 0.9} fontWeight={700} fill={strong}>{fmt(sums[i])}</text>);
    });
  } else {
    const k = el.series.length;
    const group = band * 0.7;
    const bw = group / k;
    el.series.forEach((s, si) => {
      s.values.forEach((v, i) => {
        if (v === null) return;
        const start = band * i + (band - group) / 2 + bw * si;
        if (horizontal) {
          const y = top + start;
          const x0 = Math.min(zero, vpos(v));
          marks.push(<rect key={`b${si}-${i}`} x={x0} y={y + bw * 0.08} width={Math.abs(vpos(v) - zero)} height={bw * 0.84} fill={seriesColor(si)} />);
          if (el.showDataLabels) labels.push(<text key={`t${si}-${i}`} x={vpos(v) + (v >= 0 ? fs * 0.4 : -fs * 0.4)} y={y + bw / 2 + fs * 0.32} textAnchor={v >= 0 ? "start" : "end"} fontSize={fs * 0.9} fontWeight={700} fill={strong}>{fmt(v)}</text>);
        } else {
          const x = left + start;
          const y0 = Math.min(zero, vpos(v));
          marks.push(<rect key={`b${si}-${i}`} x={x + bw * 0.08} y={y0} width={bw * 0.84} height={Math.abs(vpos(v) - zero)} fill={seriesColor(si)} />);
          if (el.showDataLabels) labels.push(<text key={`t${si}-${i}`} x={x + bw / 2} y={v >= 0 ? vpos(v) - fs * 0.45 : vpos(v) + fs * 1.1} textAnchor="middle" fontSize={fs * 0.9} fontWeight={700} fill={strong}>{fmt(v)}</text>);
        }
      });
    });
  }

  return (
    <g fontFamily={font}>
      {legend}
      {gridLines}
      {marks}
      {labels}
      {catLabels}
      {el.valueAxisTitle && !horizontal && (
        <text x={el.x + fs * 0.9} y={(top + bottom) / 2} textAnchor="middle" fontSize={fs * 0.9} fill={text} transform={`rotate(-90 ${el.x + fs * 0.9} ${(top + bottom) / 2})`}>{el.valueAxisTitle}</text>
      )}
      {el.valueAxisTitle && horizontal && (
        <text x={(left + right) / 2} y={el.y + el.height - fs * 0.3} textAnchor="middle" fontSize={fs * 0.9} fill={text}>{el.valueAxisTitle}</text>
      )}
      {el.categoryAxisTitle && !horizontal && (
        <text x={(left + right) / 2} y={el.y + el.height - fs * 0.3} textAnchor="middle" fontSize={fs * 0.9} fill={text}>{el.categoryAxisTitle}</text>
      )}
    </g>
  );
}
