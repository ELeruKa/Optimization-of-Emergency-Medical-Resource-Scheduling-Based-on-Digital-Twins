import { useMemo, useRef } from 'react';

const PLAYBACK_WINDOW_MS = 5000;
const ANIM_TICK_MS = 200;

function clamp(n, min, max) {
  return Math.min(max, Math.max(min, n));
}

function asNumber(v, fallback = 0) {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
}

function normalizePoint(p) {
  if (!p) return null;
  const lng = asNumber(p.lng, NaN);
  const lat = asNumber(p.lat, NaN);
  const t = asNumber(p.t_min ?? p.tMin, 0);
  if (!Number.isFinite(lng) || !Number.isFinite(lat)) return null;
  return {
    tMin: Math.max(0, t),
    lng,
    lat,
    status: p.status || 'idle',
    taskStage: p.task_stage || p.taskStage || 'patrol',
    assignedDistrict: p.assigned_district || p.assignedDistrict || '-',
  };
}

function normalizeTimelineEvent(e) {
  if (!e) return null;
  return normalizePoint({
    t_min: e.t_min,
    lng: e.lng,
    lat: e.lat,
    status: e.status,
    task_stage: e.task_stage,
    assigned_district: e.assigned_district,
  });
}

function interpolateSeries(points, simMinute) {
  if (!Array.isArray(points) || points.length === 0) return null;
  if (simMinute <= points[0].tMin) return { ...points[0], progress: 0 };

  for (let i = 0; i < points.length - 1; i += 1) {
    const a = points[i];
    const b = points[i + 1];
    if (simMinute > b.tMin) continue;
    const span = Math.max(1e-6, b.tMin - a.tMin);
    const t = clamp((simMinute - a.tMin) / span, 0, 1);
    return {
      lng: a.lng + (b.lng - a.lng) * t,
      lat: a.lat + (b.lat - a.lat) * t,
      status: a.status,
      taskStage: a.taskStage,
      assignedDistrict: a.assignedDistrict,
      progress: t,
    };
  }

  const last = points[points.length - 1];
  return { ...last, progress: 1 };
}

function buildSeriesMap(loopData) {
  const map = Object.create(null);
  const timeline = loopData?.simulation?.timeline_events || [];

  if (timeline.length > 0) {
    for (const e of timeline) {
      const p = normalizeTimelineEvent(e);
      if (!p) continue;
      const id = String(e.ambulance_id || '');
      if (!id) continue;
      if (!map[id]) map[id] = [];
      map[id].push(p);
    }
  } else {
    const traces = loopData?.simulation?.ambulance_traces || [];
    for (const tr of traces) {
      const id = String(tr?.id || '');
      if (!id) continue;
      map[id] = (tr.points || []).map(normalizePoint).filter(Boolean);
    }
  }

  for (const id of Object.keys(map)) {
    map[id].sort((a, b) => a.tMin - b.tMin);
  }
  return map;
}

function estimateCycleAnchorMinute(seriesMap, prevById, horizon) {
  const anchors = [];
  for (const [id, prev] of Object.entries(prevById || {})) {
    const points = seriesMap[id];
    if (!points || points.length === 0) continue;
    let best = points[0];
    let bestD2 = Number.POSITIVE_INFINITY;
    for (const p of points) {
      const d2 = (p.lng - prev.lng) ** 2 + (p.lat - prev.lat) ** 2;
      if (d2 < bestD2) {
        bestD2 = d2;
        best = p;
      }
    }
    anchors.push(clamp(best.tMin, 0, horizon));
  }

  if (anchors.length === 0) return 0;
  anchors.sort((a, b) => a - b);
  return anchors[Math.floor(anchors.length / 2)];
}

export default function useTwinState(loopData, mapState, animTick = 0, animationSpeed = 1) {
  const stitchRef = useRef({
    lastCycleId: null,
    cycleStartTick: 0,
    anchorMin: 0,
    lastAmbById: {},
  });

  return useMemo(() => {
    const hospitals = (loopData?.simulation?.hospital_beds || []).length > 0
      ? loopData.simulation.hospital_beds
      : (mapState?.hospitals || []);
    const seriesMap = buildSeriesMap(loopData);
    const horizon = Math.max(1, asNumber(loopData?.simulation?.horizon_minutes, 60));
    const cycleId = Number(loopData?.cycle_id || 0);

    if (cycleId > 0 && stitchRef.current.lastCycleId !== cycleId) {
      const anchorMin = estimateCycleAnchorMinute(seriesMap, stitchRef.current.lastAmbById, horizon);
      stitchRef.current.lastCycleId = cycleId;
      stitchRef.current.cycleStartTick = asNumber(animTick, 0);
      stitchRef.current.anchorMin = anchorMin;
    }

    const speedFactor = clamp(asNumber(animationSpeed, 1), 0.4, 3.5);
    const elapsedTicks = Math.max(0, asNumber(animTick, 0) - asNumber(stitchRef.current.cycleStartTick, 0));
    const progressedMin = ((elapsedTicks * ANIM_TICK_MS * speedFactor) / PLAYBACK_WINDOW_MS) * horizon;
    const simMinute = clamp(asNumber(stitchRef.current.anchorMin, 0) + progressedMin, 0, horizon);

    const nextAmbById = {};
    const ambulances = (mapState?.ambulances || []).map((a) => {
      const points = seriesMap[a.id] || [];
      const interp = interpolateSeries(points, simMinute);
      if (!interp) {
        const fallback = {
          ...a,
          status: a.status || 'idle',
          assignedDistrict: '-',
          taskStage: 'patrol',
          taskProgress: 0,
        };
        nextAmbById[a.id] = { lng: fallback.lng, lat: fallback.lat };
        return fallback;
      }

      const out = {
        ...a,
        lng: interp.lng,
        lat: interp.lat,
        status: interp.status,
        assignedDistrict: interp.assignedDistrict,
        taskStage: interp.taskStage,
        taskProgress: clamp(interp.progress, 0, 1),
      };
      nextAmbById[a.id] = { lng: out.lng, lat: out.lat };
      return out;
    });

    stitchRef.current.lastAmbById = nextAmbById;

    const callEvents = loopData?.simulation?.call_events || [];
    const demandHeat = callEvents.slice(-120).map((evt, idx) => ({
      district: evt.district || `evt-${idx}`,
      lng: asNumber(evt.call_lng, 121.47),
      lat: asNumber(evt.call_lat, 31.23),
      value: Math.max(1, asNumber(evt.wait_min, 0) + 1),
    }));

    return {
      ambulances,
      hospitals,
      demandHeat,
    };
  }, [loopData, mapState, animTick, animationSpeed]);
}
