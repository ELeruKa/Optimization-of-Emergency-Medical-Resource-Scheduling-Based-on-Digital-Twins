import { useEffect, useMemo, useRef, useState } from 'react';

const DEFAULT_CENTER = [121.4737, 31.2304];
const DEFAULT_ZOOM = 10.8;
const MAPMOST_SDK = 'https://delivery.mapmost.com/cdn/sdk/webgl/v9.13.0-beta/mapmost-webgl-min.js';
const MAX_TRAIL_POINTS = 30;

function featureCollection(features = []) {
  return { type: 'FeatureCollection', features };
}

function clampProgress(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) {
    return 0;
  }
  return Math.min(1, Math.max(0, n));
}

function asNumber(v, fallback = 0) {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
}

function taskStageText(stage) {
  const map = {
    dispatch: '前往现场',
    on_scene: '现场处置',
    transport: '转运送医',
    handoff: '医院交接',
    return: '返程归位',
    patrol: '站点巡航',
  };
  return map[stage] || '待命';
}

function statusText(status) {
  const map = {
    idle: '空闲',
    dispatching: '派遣中',
    busy: '执行中',
  };
  return map[status] || status || '未知';
}

function makePointFeature(item) {
  const bedsTotal = Number(item.beds_total || 0);
  const bedsAvail = Number(item.beds_available || 0);
  const bedsRatio = bedsTotal > 0 ? bedsAvail / bedsTotal : 1;
  return {
    type: 'Feature',
    geometry: { type: 'Point', coordinates: [item.lng, item.lat] },
    properties: {
      id: item.id,
      name: item.name,
      status: item.status || '',
      assignedDistrict: item.assignedDistrict || '',
      taskStage: item.taskStage || 'patrol',
      taskProgress: clampProgress(item.taskProgress),
      beds_total: bedsTotal,
      beds_available: bedsAvail,
      beds_ratio: bedsRatio,
      value: item.value || 0,
    },
  };
}

function makeTrailFeature(ambulance, points) {
  return {
    type: 'Feature',
    geometry: {
      type: 'LineString',
      coordinates: points,
    },
    properties: {
      id: ambulance.id,
      status: ambulance.status || 'idle',
    },
  };
}

function distance(a, b) {
  if (!a || !b) {
    return Infinity;
  }
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

function updateTrails(trailsMap, ambulances) {
  const activeIds = new Set();

  for (const amb of ambulances) {
    if (!Number.isFinite(amb.lng) || !Number.isFinite(amb.lat)) {
      continue;
    }
    const id = amb.id;
    activeIds.add(id);

    const nextPoint = [amb.lng, amb.lat];
    const trail = trailsMap[id] || [];
    const tail = trail[trail.length - 1];

    if (distance(tail, nextPoint) > 0.00003) {
      trail.push(nextPoint);
      if (trail.length > MAX_TRAIL_POINTS) {
        trail.splice(0, trail.length - MAX_TRAIL_POINTS);
      }
      trailsMap[id] = trail;
    } else if (!trailsMap[id]) {
      trailsMap[id] = [nextPoint];
    }
  }

  for (const id of Object.keys(trailsMap)) {
    if (!activeIds.has(id)) {
      delete trailsMap[id];
    }
  }
}

function buildTrailFeatures(ambulances, trailsMap) {
  const features = [];
  for (const amb of ambulances) {
    const trail = trailsMap[amb.id] || [];
    if (trail.length >= 2) {
      features.push(makeTrailFeature(amb, trail));
    }
  }
  return features;
}

function toPercent(points, lng, lat) {
  if (!points.length) {
    return { x: 50, y: 50 };
  }
  const lngs = points.map((p) => p.lng);
  const lats = points.map((p) => p.lat);
  const minLng = Math.min(...lngs) - 0.03;
  const maxLng = Math.max(...lngs) + 0.03;
  const minLat = Math.min(...lats) - 0.02;
  const maxLat = Math.max(...lats) + 0.02;

  const x = ((lng - minLng) / Math.max(1e-6, maxLng - minLng)) * 100;
  const y = 100 - ((lat - minLat) / Math.max(1e-6, maxLat - minLat)) * 100;
  return { x, y };
}

function normalizeAmbulance(item) {
  if (!item) {
    return null;
  }
  const source = item.properties || item;
  return {
    id: String(source.id || '').replace(/^A/, '') || source.id,
    status: source.status || 'idle',
    assignedDistrict: source.assignedDistrict || '-',
    taskStage: source.taskStage || 'patrol',
    taskProgress: clampProgress(source.taskProgress),
  };
}

function AmbulanceHoverCard({ ambulance }) {
  if (!ambulance) {
    return null;
  }

  return (
    <div className="map-hover-card">
      <div className="map-hover-title">急救车-{ambulance.id}</div>
      <div className="map-hover-line">状态: {statusText(ambulance.status)}</div>
      <div className="map-hover-line">任务阶段: {taskStageText(ambulance.taskStage)}</div>
      <div className="map-hover-line">目标区域: {ambulance.assignedDistrict || '-'}</div>
      <div className="map-hover-line">阶段进度: {(asNumber(ambulance.taskProgress) * 100).toFixed(0)}%</div>
    </div>
  );
}

function FallbackTwinMap({ ambulances, hospitals, demandHeat, reason, trailsById, hoveredAmbulance, onHoverAmbulance, onLeaveAmbulance }) {
  const allPoints = [...ambulances, ...hospitals, ...demandHeat];

  return (
    <div className="fallback-map-wrap">
      <div className="fallback-map-tip">Mapmost SDK 加载失败，已切换本地孪生动画地图（{reason || '网络或授权限制'}）</div>
      <div className="fallback-map-scene" onMouseLeave={onLeaveAmbulance}>
        <div className="fallback-grid" />

        <svg className="fallback-trail-overlay" viewBox="0 0 100 100" preserveAspectRatio="none">
          {ambulances.map((a) => {
            const trail = trailsById[a.id] || [];
            if (trail.length < 2) {
              return null;
            }
            const points = trail
              .map((p) => {
                const pos = toPercent(allPoints, p[0], p[1]);
                return `${pos.x},${pos.y}`;
              })
              .join(' ');
            return (
              <polyline
                key={`trail-${a.id}`}
                className={`fallback-trail ${a.status || 'idle'}`}
                points={points}
              />
            );
          })}
        </svg>

        {demandHeat.map((d, idx) => {
          const p = toPercent(allPoints, d.lng, d.lat);
          return (
            <div
              key={`d-${d.district}-${idx}`}
              className="fallback-demand"
              style={{ left: `${p.x}%`, top: `${p.y}%`, width: `${8 + d.value * 0.8}px`, height: `${8 + d.value * 0.8}px` }}
              title={`${d.district} 需求权重 ${d.value}`}
            />
          );
        })}

        {hospitals.map((h) => {
          const p = toPercent(allPoints, h.lng, h.lat);
          const bedsTotal = Number(h.beds_total || 0);
          const bedsAvail = Number(h.beds_available || 0);
          return (
            <div
              key={h.id}
              className="fallback-hospital"
              style={{ left: `${p.x}%`, top: `${p.y}%` }}
              title={`${h.name} 床位 ${bedsAvail}/${bedsTotal}`}
            >
              <span className="fallback-hospital-dot" />
              <span className="fallback-label">{h.name} {bedsAvail}/{bedsTotal}</span>
            </div>
          );
        })}

        {ambulances.map((a) => {
          const p = toPercent(allPoints, a.lng, a.lat);
          return (
            <div
              key={a.id}
              className={`fallback-ambulance ${a.status || 'idle'}`}
              style={{ left: `${p.x}%`, top: `${p.y}%` }}
              title={`急救车-${a.id} 状态:${a.status || 'idle'} 区域:${a.assignedDistrict || '-'}`}
              onMouseEnter={() => onHoverAmbulance(normalizeAmbulance(a))}
            >
              <span className="fallback-ambulance-dot" />
            </div>
          );
        })}

        <AmbulanceHoverCard ambulance={hoveredAmbulance} />
      </div>
    </div>
  );
}

export default function MapmostTwinMap({ ambulances = [], hospitals = [], demandHeat = [] }) {
  const mapRef = useRef(null);
  const containerRef = useRef(null);
  const latestRef = useRef({ ambulances, hospitals, demandHeat });
  const trailsRef = useRef({});
  const [mode, setMode] = useState('loading');
  const [fallbackReason, setFallbackReason] = useState('');
  const [hoveredAmbulance, setHoveredAmbulance] = useState(null);

  latestRef.current = { ambulances, hospitals, demandHeat };

  useEffect(() => {
    updateTrails(trailsRef.current, ambulances);
  }, [ambulances]);

  const trailsById = useMemo(() => {
    const result = {};
    for (const amb of ambulances) {
      const points = trailsRef.current[amb.id] || [];
      if (points.length >= 2) {
        result[amb.id] = points;
      }
    }
    return result;
  }, [ambulances]);

  const updateSources = () => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) {
      return;
    }

    const { ambulances: amb, hospitals: hos, demandHeat: heat } = latestRef.current;
    updateTrails(trailsRef.current, amb);

    const hospitalSource = map.getSource('hospital_source');
    const ambulanceSource = map.getSource('ambulance_source');
    const demandSource = map.getSource('demand_source');
    const trailSource = map.getSource('ambulance_trail_source');

    if (hospitalSource) {
      hospitalSource.setData(featureCollection(hos.map(makePointFeature)));
    }
    if (ambulanceSource) {
      ambulanceSource.setData(featureCollection(amb.map(makePointFeature)));
    }
    if (demandSource) {
      demandSource.setData(featureCollection(heat.map((d) => makePointFeature(d))));
    }
    if (trailSource) {
      trailSource.setData(featureCollection(buildTrailFeatures(amb, trailsRef.current)));
    }
  };

  const initMap = () => {
    if (!window.mapmost || mapRef.current || !containerRef.current) {
      return;
    }

    const style ={
          "version": 8,
          "sources": {
            "gaode-tiles": {
              "type": "raster",
              "tiles": ["https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=7&x={x}&y={y}&z={z}"],
              "tileSize": 256
            }
          },
          "layers": [{
            "id": "gaode-tiles",
            "type": "raster",
            "source": "gaode-tiles",
            "minzoom": 0,
            "maxzoom": 19
          }]
        };

    try {
      const map = new window.mapmost.Map({
        container: containerRef.current,
        style,
        center: DEFAULT_CENTER,
        zoom: DEFAULT_ZOOM,
        userId: import.meta.env.VITE_MAPMOST_USER_ID || '',
      });

      map.on('load', () => {
        map.addSource('hospital_source', { type: 'geojson', data: featureCollection([]) });
        map.addSource('ambulance_source', { type: 'geojson', data: featureCollection([]) });
        map.addSource('demand_source', { type: 'geojson', data: featureCollection([]) });
        map.addSource('ambulance_trail_source', { type: 'geojson', data: featureCollection([]) });

        map.addLayer({
          id: 'demand_heat_layer',
          type: 'circle',
          source: 'demand_source',
          paint: {
            'circle-radius': ['interpolate', ['linear'], ['get', 'value'], 0, 8, 20, 28],
            'circle-color': ['interpolate', ['linear'], ['get', 'value'], 0, '#fef3c7', 6, '#f59e0b', 12, '#ea580c', 20, '#b91c1c'],
            'circle-opacity': 0.38,
          },
        });

        map.addLayer({
          id: 'ambulance_trail_layer',
          type: 'line',
          source: 'ambulance_trail_source',
          paint: {
            'line-color': ['case', ['==', ['get', 'status'], 'busy'], '#ef4444', ['==', ['get', 'status'], 'dispatching'], '#f97316', '#16a34a'],
            'line-width': 2,
            'line-opacity': 0.48,
          },
        });

        map.addLayer({
          id: 'hospital_layer',
          type: 'circle',
          source: 'hospital_source',
          paint: {
            'circle-radius': 9,
            'circle-color': [
              'interpolate',
              ['linear'],
              ['get', 'beds_ratio'],
              0, '#b91c1c',
              0.25, '#f97316',
              0.5, '#f59e0b',
              0.75, '#16a34a',
              1, '#2563eb',
            ],
            'circle-stroke-width': 2,
            'circle-stroke-color': '#ffffff',
          },
        });

        map.addLayer({
          id: 'hospital_label',
          type: 'symbol',
          source: 'hospital_source',
          layout: {
            'text-field': [
              'concat',
              ['get', 'name'],
              ' ',
              ['to-string', ['get', 'beds_available']],
              '/',
              ['to-string', ['get', 'beds_total']],
            ],
            'text-size': 11,
            'text-offset': [0, 1.2],
            'text-anchor': 'top',
          },
          paint: { 'text-color': '#0f172a' },
        });

        map.addLayer({
          id: 'ambulance_layer',
          type: 'circle',
          source: 'ambulance_source',
          paint: {
            'circle-radius': 7,
            'circle-color': ['case', ['==', ['get', 'status'], 'busy'], '#ef4444', ['==', ['get', 'status'], 'dispatching'], '#f97316', '#16a34a'],
            'circle-stroke-width': 1.5,
            'circle-stroke-color': '#ffffff',
          },
        });

        map.addLayer({
          id: 'ambulance_label',
          type: 'symbol',
          source: 'ambulance_source',
          layout: {
            'text-field': ['concat', '急救车-', ['to-string', ['get', 'id']]],
            'text-size': 10,
            'text-offset': [0, 1.1],
            'text-anchor': 'top',
          },
          paint: { 'text-color': '#7f1d1d' },
        });

        map.on('mousemove', 'ambulance_layer', (e) => {
          map.getCanvas().style.cursor = 'pointer';
          const feature = e.features?.[0];
          if (feature) {
            setHoveredAmbulance(normalizeAmbulance(feature));
          }
        });

        map.on('mouseleave', 'ambulance_layer', () => {
          map.getCanvas().style.cursor = '';
          setHoveredAmbulance(null);
        });

        mapRef.current = map;
        setMode('mapmost');
        updateSources();
      });

      map.on('error', () => {
        setMode('fallback');
        setFallbackReason('地图样式或授权不可用');
      });
    } catch (err) {
      setMode('fallback');
      setFallbackReason('地图初始化异常');
    }
  };

  useEffect(() => {
    let timeoutId;
    if (window.mapmost) {
      initMap();
      return () => {};
    }

    const script = document.createElement('script');
    script.src = MAPMOST_SDK;
    script.async = true;

    script.onload = () => {
      initMap();
    };

    script.onerror = () => {
      setMode('fallback');
      setFallbackReason('SDK 脚本加载失败');
    };

    timeoutId = window.setTimeout(() => {
      if (!window.mapmost && mode !== 'mapmost') {
        setMode('fallback');
        setFallbackReason('SDK 加载超时');
      }
    }, 6500);

    document.head.appendChild(script);

    return () => {
      clearTimeout(timeoutId);
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (mode === 'mapmost') {
      updateSources();
    }
  }, [ambulances, hospitals, demandHeat, mode]);

  if (mode === 'fallback') {
    return (
      <FallbackTwinMap
        ambulances={ambulances}
        hospitals={hospitals}
        demandHeat={demandHeat}
        reason={fallbackReason}
        trailsById={trailsById}
        hoveredAmbulance={hoveredAmbulance}
        onHoverAmbulance={setHoveredAmbulance}
        onLeaveAmbulance={() => setHoveredAmbulance(null)}
      />
    );
  }

  return (
    <div className="map-frame">
      <div className="map-wrap" ref={containerRef} />
      <AmbulanceHoverCard ambulance={hoveredAmbulance} />
    </div>
  );
}
