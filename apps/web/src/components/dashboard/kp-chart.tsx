"use client";
import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { KpData } from "@/lib/types";

echarts.use([BarChart, GridComponent, TooltipComponent, MarkLineComponent, CanvasRenderer]);

export function kpColor(kp: number): string {
  const k = Math.floor(kp + 1e-9);
  if (k >= 7) return "#e0614f";
  if (k >= 5) return "#d9a23a";
  if (k >= 4) return "#c2b45a";
  return "#4c9eeb";
}

/** Observed Kp, one bar per 3-hour interval. Colour encodes NOAA G-scale band. */
export function KpChart({ series, height = 180 }: { series: KpData["series"]; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: "canvas" });
    chart.setOption({
      animation: false,
      grid: { left: 28, right: 8, top: 10, bottom: 22 },
      tooltip: {
        trigger: "axis", backgroundColor: "#10141a", borderColor: "#2b3440", textStyle: { color: "#e6e9ee", fontSize: 11 },
        formatter: (p: { dataIndex: number }[]) => {
          const d = series[p[0].dataIndex];
          return `${d.time_tag.replace("T", " ").slice(0, 16)} UTC (3 h)<br/>Kp <b>${d.kp.toFixed(2)}</b> ${d.g_scale ?? "below storm level"}<br/><span style="color:#8b95a3">Observed · NOAA SWPC (provisional)</span>`;
        },
      },
      xAxis: {
        type: "category", data: series.map((d) => d.time_tag),
        axisLabel: { color: "#5d6672", fontSize: 10, formatter: (v: string) => (v.slice(11, 13) === "00" ? v.slice(5, 10) : ""), interval: 0 },
        axisLine: { lineStyle: { color: "#2b3440" } }, axisTick: { show: false },
      },
      yAxis: { type: "value", min: 0, max: 9, interval: 3, axisLabel: { color: "#5d6672", fontSize: 10 }, splitLine: { lineStyle: { color: "#1f2630" } } },
      series: [{
        type: "bar", barCategoryGap: "15%",
        data: series.map((d) => ({ value: d.kp, itemStyle: { color: kpColor(d.kp) } })),
        markLine: { symbol: "none", silent: true, label: { show: true, formatter: "G1", color: "#d9a23a", fontSize: 10, position: "insideEndTop" },
          lineStyle: { color: "#d9a23a", type: "dashed", width: 1 }, data: [{ yAxis: 5 }] },
      }],
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.dispose(); };
  }, [series]);
  return <div ref={ref} style={{ height }} className="w-full" role="img" aria-label="Bar chart of observed planetary Kp index per 3-hour interval" />;
}
