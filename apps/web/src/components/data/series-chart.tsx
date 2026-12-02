"use client";
import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { LineChart, ScatterChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

echarts.use([LineChart, ScatterChart, GridComponent, TooltipComponent, MarkLineComponent, LegendComponent, DataZoomComponent, CanvasRenderer]);

const PALETTE = ["#4c9eeb", "#36c2d9", "#a48be0", "#d9a23a", "#3fb67a"];

export interface ChartSeries { name: string; points: [string, number | null][]; color?: string; dashed?: boolean }

/** Time-series chart for measured / modelled values. Gaps stay gaps (connectNulls=false). */
export function SeriesChart({ series, unit, height = 200, log = false, thresholds = [], nowLine = false, yMin, yMax, ariaLabel }: {
  series: ChartSeries[]; unit: string; height?: number; log?: boolean; thresholds?: { value: number; label: string; color?: string }[];
  nowLine?: boolean; yMin?: number; yMax?: number; ariaLabel: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: "canvas" });
    const marks = thresholds.map((t) => ({ yAxis: t.value, label: { formatter: t.label, color: t.color ?? "#d9a23a", fontSize: 10, position: "insideEndTop" as const },
      lineStyle: { color: t.color ?? "#d9a23a", type: "dashed" as const, width: 1 } }));
    chart.setOption({
      animation: false, color: PALETTE,
      grid: { left: 52, right: 14, top: series.length > 1 ? 26 : 12, bottom: 26 },
      legend: series.length > 1 ? { top: 0, right: 0, textStyle: { color: "#8b95a3", fontSize: 10 }, itemHeight: 6 } : undefined,
      tooltip: { trigger: "axis", backgroundColor: "#10141a", borderColor: "#2b3440", textStyle: { color: "#e6e9ee", fontSize: 11 },
        valueFormatter: (v: number | null) => (v == null ? "missing" : `${log ? v.toExponential(2) : +v.toFixed(3)} ${unit}`) },
      xAxis: { type: "time", axisLabel: { color: "#5d6672", fontSize: 10 }, axisLine: { lineStyle: { color: "#2b3440" } }, splitLine: { show: false } },
      yAxis: { type: log ? "log" : "value", min: yMin, max: yMax, name: unit, nameTextStyle: { color: "#5d6672", fontSize: 10 }, scale: !log,
        axisLabel: { color: "#5d6672", fontSize: 10, formatter: log ? (v: number) => v.toExponential(0) : undefined }, splitLine: { lineStyle: { color: "#1f2630" } } },
      dataZoom: [{ type: "inside" }],
      series: series.map((s, i) => ({
        name: s.name, type: "line", showSymbol: s.points.length < 60, symbolSize: 3, connectNulls: false, sampling: "lttb",
        lineStyle: { width: 1.3, type: s.dashed ? "dashed" : "solid", color: s.color ?? PALETTE[i % PALETTE.length] },
        itemStyle: { color: s.color ?? PALETTE[i % PALETTE.length] },
        data: s.points.map(([t, v]) => [t, v]),
        markLine: i === 0 && (marks.length || nowLine) ? { symbol: "none", silent: true, data: [...marks, ...(nowLine ? [{ xAxis: new Date().toISOString(),
          label: { formatter: "now", color: "#8b95a3", fontSize: 10 }, lineStyle: { color: "#8b95a3", type: "dotted" as const } }] : [])] } : undefined,
      })),
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.dispose(); };
  }, [series, unit, log, thresholds, nowLine, yMin, yMax]);
  return <div ref={ref} style={{ height }} className="w-full" role="img" aria-label={ariaLabel} />;
}
