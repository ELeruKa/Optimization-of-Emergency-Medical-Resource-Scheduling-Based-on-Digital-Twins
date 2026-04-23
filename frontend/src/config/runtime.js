function readPositiveInt(raw, fallback) {
  const n = Number(raw);
  if (!Number.isFinite(n)) return fallback;
  const i = Math.floor(n);
  return i > 0 ? i : fallback;
}

export const DEFAULT_TOTAL_BEDS = readPositiveInt(import.meta.env.VITE_DEFAULT_TOTAL_BEDS, 460);
