import next from "eslint-config-next";

const config = [
  ...next,
  { ignores: [".next/**", "public/cesium/**", "node_modules/**", "next-env.d.ts"] },
];
export default config;
