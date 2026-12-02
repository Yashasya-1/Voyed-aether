/** Colour scales for globe layers: fixed physical ranges so colours are comparable over time. */
export type ScaleKey = "air_temperature_2m" | "precipitation" | "wind_speed_10m" | "pressure_msl" | "cloud_cover";

export const SCALES: Record<ScaleKey, { label: string; unit: string; stops: [number, [number, number, number]][] }> = {
  air_temperature_2m: { label: "Air temperature 2 m", unit: "°C", stops: [[-10, [49, 54, 149]], [0, [69, 117, 180]], [10, [145, 191, 219]], [20, [254, 224, 144]], [30, [252, 141, 89]], [40, [215, 48, 39]], [48, [120, 0, 30]]] },
  precipitation: { label: "Precipitation (hourly)", unit: "mm", stops: [[0, [235, 240, 245]], [1, [158, 202, 225]], [5, [66, 146, 198]], [10, [33, 113, 181]], [20, [8, 48, 107]]] },
  wind_speed_10m: { label: "Wind speed 10 m", unit: "m/s", stops: [[0, [230, 245, 230]], [5, [161, 217, 155]], [10, [254, 224, 144]], [15, [252, 141, 89]], [25, [165, 0, 38]]] },
  pressure_msl: { label: "Mean sea-level pressure", unit: "hPa", stops: [[980, [94, 60, 153]], [995, [178, 171, 210]], [1005, [247, 247, 247]], [1015, [253, 184, 99]], [1035, [230, 97, 1]]] },
  cloud_cover: { label: "Total cloud cover", unit: "%", stops: [[0, [30, 40, 55]], [50, [130, 140, 150]], [100, [240, 240, 240]]] },
};

export function colourFor(key: ScaleKey, v: number): [number, number, number] {
  const s = SCALES[key].stops;
  if (v <= s[0][0]) return s[0][1];
  if (v >= s[s.length - 1][0]) return s[s.length - 1][1];
  for (let i = 1; i < s.length; i++) {
    if (v <= s[i][0]) {
      const [x0, c0] = s[i - 1], [x1, c1] = s[i];
      const f = (v - x0) / (x1 - x0);
      return [0, 1, 2].map((k) => Math.round(c0[k] + f * (c1[k] - c0[k]))) as [number, number, number];
    }
  }
  return s[s.length - 1][1];
}
