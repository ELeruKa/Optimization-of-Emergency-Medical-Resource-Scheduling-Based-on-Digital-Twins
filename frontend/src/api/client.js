import { DEFAULT_TOTAL_BEDS } from '../config/runtime';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json();
}

export function getMapState() {
  return request('/map/state');
}

export function runLoopCycle(params = {}) {
  const query = new URLSearchParams({
    model: params.model || 'arima',
    algorithm: params.algorithm || 'mopso',
    total_ambulances: String(params.totalAmbulances || 30),
    total_beds: String(params.totalBeds || DEFAULT_TOTAL_BEDS),
    hospital_policy: params.hospitalPolicy || 'nearest_available',
  });
  return request(`/loop/run-cycle?${query.toString()}`, { method: 'POST' });
}

export function injectEvent({ district, intensity, durationCycles }) {
  return request('/loop/inject-event', {
    method: 'POST',
    body: JSON.stringify({
      district,
      intensity,
      duration_cycles: durationCycles,
    }),
  });
}

export function runComparison({
  runId = '',
  model = 'arima',
  saveOutputs = true,
  totalAmbulances = 30,
  totalBeds = DEFAULT_TOTAL_BEDS,
  hospitalPolicy = 'nearest_available',
} = {}) {
  const query = new URLSearchParams({
    run_id: runId,
    model,
    save_outputs: String(saveOutputs),
    total_ambulances: String(totalAmbulances),
    total_beds: String(totalBeds),
    hospital_policy: hospitalPolicy,
  });
  return request(`/compare?${query.toString()}`);
}
