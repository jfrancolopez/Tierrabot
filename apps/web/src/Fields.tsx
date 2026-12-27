import { useState } from "react";
import { display, metres, units, type Unit } from "./units";

export function Units({
  unit,
  set,
}: {
  unit: Unit;
  set: (unit: Unit) => void;
}) {
  return (
    <label>
      Length units
      <select
        value={unit}
        onChange={(e) => {
          const u = e.target.value as Unit;
          localStorage.setItem("tierra.units", u);
          set(u);
        }}
      >
        {Object.keys(units).map((u) => (
          <option key={u}>{u}</option>
        ))}
      </select>
    </label>
  );
}
export function useUnits() {
  const saved = localStorage.getItem("tierra.units") as Unit;
  return useState<Unit>(Object.keys(units).includes(saved) ? saved : "m");
}
export function Num({
  title,
  value,
  set,
  unit,
  optional = false,
  min,
  max,
  step = "any",
}: {
  title: string;
  value: number | null;
  set: (n: number) => void;
  unit?: Unit;
  optional?: boolean;
  min?: number;
  max?: number;
  step?: string;
}) {
  const [text, edit] = useState<string | null>(null);
  return (
    <label>
      {title}
      {unit && ` (${unit})`}
      <input
        type="number"
        inputMode="decimal"
        required={!optional}
        placeholder="Uncalibrated"
        min={unit && min != null ? min / units[unit] : min}
        max={unit && max != null ? max / units[unit] : max}
        step={step}
        value={
          text ??
          (value == null
            ? ""
            : unit
              ? display(value, unit)
              : Number(value.toFixed(6)))
        }
        onFocus={(e) => e.currentTarget.select()}
        onChange={(e) => {
          edit(e.target.value);
          const n = e.target.valueAsNumber;
          if (Number.isFinite(n) && e.target.validity.valid)
            set(unit ? metres(n, unit) : n);
          else if (optional && !e.target.value) set(NaN);
        }}
        onBlur={() => edit(null)}
      />
    </label>
  );
}
