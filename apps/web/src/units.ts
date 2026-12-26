export const units = { m: 1, cm: 0.01, ft: 0.3048, in: 0.0254 };
export type Unit = keyof typeof units;
export function metres(value: number, u: Unit) {
  const result = value * units[u];
  if (!Number.isFinite(result)) throw Error("Invalid distance");
  return result;
}
export function display(m: number, u: Unit) {
  return Number((m / units[u]).toFixed(5));
}
export const degrees = (a: number) => (a * 180) / Math.PI;
export const radians = (a: number) => (a * Math.PI) / 180;
