/**
 * Dashboard Page JS — Map + District List
 */
let map, districtLayer = null, floodLayer = null, buildingsLayer = null, routesLayer = null;
let districtMarkers = [];
let districtsData = [];
let selectedDistrict = null;
let selectedYear = 2025;

document.addEventListener('DOMContentLoaded', () => {
    initMap();
    loadDistricts();
    setupEvents();
});

function initMap() {
    map = L.map('map', { center: [26.8, 82.0], zoom: 7, zoomControl: true, minZoom: 6, maxZoom: 16 });
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; CARTO | Hydro-Sentinel', maxZoom: 18, subdomains: 'abcd'
    }).addTo(map);
    L.control.scale({ imperial: false, position: 'bottomleft' }).addTo(map);
}

async function loadDistricts() {
    try {
        const res = await fetch('/api/districts');
        const data = await res.json();
        districtsData = data.districts;

        // Season
        const sn = document.getElementById('season-name');
        const sf = document.getElementById('season-factor-val');
        const ns = document.getElementById('nav-season');
        if (sn) sn.textContent = data.season || '--';
        if (sf) sf.textContent = data.seasonal_factor || '--';
        if (ns) ns.textContent = data.season || '--';

        // Quick stats
        const risks = districtsData.map(d => d.current_risk || 0);
        const hi = document.getElementById('qs-highest');
        const av = document.getElementById('qs-avg');
        if (hi) {
            const maxD = districtsData.reduce((a, b) => (a.current_risk > b.current_risk ? a : b));
            hi.textContent = maxD.name + ' (' + (maxD.current_risk * 100).toFixed(1) + '%)';
        }
        if (av) av.textContent = (risks.reduce((a, b) => a + b, 0) / risks.length * 100).toFixed(1) + '%';

        renderDistrictList(districtsData);
        loadBoundaries();
    } catch (e) { console.error('Load districts:', e); }
}

function renderDistrictList(districts) {
    const list = document.getElementById('district-list');
    list.innerHTML = districts.map(d => {
        const risk = d.current_risk || 0;
        const label = d.current_risk_label || 'N/A';
        return `<div class="district-item" data-name="${d.name}" onclick="selectDistrict('${d.name}')">
            <div style="display:flex;align-items:center;gap:8px">
                <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${getRiskColor(risk)};flex-shrink:0"></span>
                <span class="district-item-name">${d.name}</span>
            </div>
            <span class="district-item-risk" style="background:${getRiskColor(risk)}22;color:${getRiskColor(risk)}">${label}</span>
        </div>`;
    }).join('');
}

async function loadBoundaries() {
    try {
        const res = await fetch('/api/district-boundaries');
        const geojson = await res.json();
        if (districtLayer) map.removeLayer(districtLayer);

        districtLayer = L.geoJSON(geojson, {
            style: f => {
                const d = districtsData.find(x => x.name === f.properties.name);
                const risk = d ? d.current_risk : 0;
                return { color: getRiskColor(risk), weight: 2.5, opacity: 0.85, fillColor: getRiskColor(risk), fillOpacity: 0.15, dashArray: '6,4' };
            },
            onEachFeature: (f, layer) => {
                layer.on('click', () => selectDistrict(f.properties.name));
                layer.on('mouseover', e => {
                    e.target.setStyle({ fillOpacity: 0.35, weight: 4, dashArray: '' });
                    e.target.bringToFront();
                    const d = districtsData.find(x => x.name === f.properties.name);
                    layer.bindTooltip(`<b>${f.properties.name}</b><br>Current: ${d ? d.current_risk_label : 'N/A'} (${((d?.current_risk || 0) * 100).toFixed(0)}%)`, { className: 'custom-tooltip', sticky: true }).openTooltip();
                });
                layer.on('mouseout', e => districtLayer.resetStyle(e.target));
            }
        }).addTo(map);

        // Markers
        districtMarkers.forEach(m => map.removeLayer(m));
        districtMarkers = [];
        districtsData.forEach(d => {
            const r = 4 + (d.current_risk || 0) * 12;
            const m = L.circleMarker([d.lat, d.lon], { radius: r, fillColor: getRiskColor(d.current_risk || 0), color: 'rgba(255,255,255,0.4)', weight: 1.5, fillOpacity: 0.65 }).addTo(map);
            m.on('click', () => selectDistrict(d.name));
            m.bindTooltip(`<b>${d.name}</b>`, { className: 'custom-tooltip', direction: 'top', offset: [0, -r] });
            districtMarkers.push(m);
        });

        addRiverLabels();
    } catch (e) { console.error('Load boundaries:', e); }
}

function addRiverLabels() {
    const rivers = [
        { name: "Ganga", lat: 25.4, lon: 82.5, angle: -10 },
        { name: "Ghaghra", lat: 27.0, lon: 82.0, angle: -5 },
        { name: "Rapti", lat: 26.9, lon: 83.0, angle: -8 },
        { name: "Yamuna", lat: 25.6, lon: 81.5, angle: -15 },
        { name: "Gandak", lat: 26.8, lon: 83.8, angle: -12 }
    ];
    rivers.forEach(r => {
        L.marker([r.lat, r.lon], {
            icon: L.divIcon({ className: 'river-label', html: `<div style="color:rgba(96,165,250,0.45);font-size:13px;font-weight:700;font-style:italic;letter-spacing:3px;white-space:nowrap;transform:rotate(${r.angle}deg);pointer-events:none">${r.name}</div>`, iconSize: [120, 20] }),
            interactive: false
        }).addTo(map);
    });
}

function selectDistrict(name) {
    selectedDistrict = districtsData.find(d => d.name === name);
    if (!selectedDistrict) return;

    document.querySelectorAll('.district-item').forEach(el => el.classList.toggle('active', el.dataset.name === name));

    // Show quick info
    const info = document.getElementById('dash-district-info');
    info.classList.remove('hidden');
    document.getElementById('ddi-name').textContent = name;
    document.getElementById('ddi-risk').textContent = (selectedDistrict.current_risk * 100).toFixed(1) + '%';
    document.getElementById('ddi-rivers').textContent = selectedDistrict.rivers.join(', ');
    document.getElementById('ddi-pop').textContent = formatNumber(selectedDistrict.population);

    const badge = document.getElementById('ddi-risk-badge');
    badge.textContent = selectedDistrict.current_risk_label;
    badge.style.color = getRiskColor(selectedDistrict.current_risk);
    badge.style.background = getRiskColor(selectedDistrict.current_risk) + '22';

    document.getElementById('ddi-predict-link').href = '/predictions?district=' + encodeURIComponent(name);
    document.getElementById('ddi-risk-link').href = '/risk?district=' + encodeURIComponent(name);

    map.flyTo([selectedDistrict.lat, selectedDistrict.lon], 10, { duration: 1.5 });
    if (districtLayer) {
        districtLayer.eachLayer(layer => {
            if (layer.feature?.properties.name === name) {
                layer.setStyle({ fillOpacity: 0.35, weight: 4, dashArray: '', color: '#60a5fa' });
                layer.bringToFront();
            } else if (layer.feature) districtLayer.resetStyle(layer);
        });
    }
    loadFloodData(name, selectedYear);
}

async function loadFloodData(name, year) {
    try {
        const res = await fetch(`/api/flood-data/${encodeURIComponent(name)}/${year}`);
        const data = await res.json();
        if (data.status === 'success') {
            if (floodLayer) map.removeLayer(floodLayer);
            floodLayer = L.geoJSON(data.flood_map, {
                style: f => {
                    const sev = f.properties.severity;
                    const color = sev === 'Critical' ? '#ff0000' : sev === 'Severe' ? '#ff4500' : sev === 'Moderate' ? '#ffa500' : '#ffd700';
                    return { color, weight: 1.5, opacity: 0.85, fillColor: color, fillOpacity: 0.35 };
                }
            });
            if (document.getElementById('toggle-flood').checked) floodLayer.addTo(map);
        }
    } catch (e) { console.error('Load flood:', e); }
}

function setupEvents() {
    document.querySelectorAll('.year-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.year-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            selectedYear = parseInt(tab.dataset.year);
            if (selectedDistrict) loadFloodData(selectedDistrict.name, selectedYear);
        });
    });

    document.getElementById('toggle-districts')?.addEventListener('change', e => {
        if (districtLayer) e.target.checked ? districtLayer.addTo(map) : map.removeLayer(districtLayer);
        districtMarkers.forEach(m => e.target.checked ? m.addTo(map) : map.removeLayer(m));
    });
    document.getElementById('toggle-flood')?.addEventListener('change', e => {
        if (floodLayer) e.target.checked ? floodLayer.addTo(map) : map.removeLayer(floodLayer);
    });
    document.getElementById('toggle-buildings')?.addEventListener('change', e => {
        if (buildingsLayer) e.target.checked ? buildingsLayer.addTo(map) : map.removeLayer(buildingsLayer);
    });
    document.getElementById('toggle-routes')?.addEventListener('change', e => {
        if (routesLayer) e.target.checked ? routesLayer.addTo(map) : map.removeLayer(routesLayer);
    });

    document.getElementById('district-search')?.addEventListener('input', e => {
        const q = e.target.value.toLowerCase();
        renderDistrictList(districtsData.filter(d => d.name.toLowerCase().includes(q) || d.rivers.some(r => r.toLowerCase().includes(q))));
    });
}

function getRiskColor(s) {
    return s >= 0.9 ? '#ff0000' : s >= 0.8 ? '#ff4500' : s >= 0.7 ? '#ff8c00' : s >= 0.5 ? '#ffd700' : s >= 0.3 ? '#32cd32' : '#00ced1';
}

function formatNumber(n) {
    return n >= 1e7 ? (n / 1e7).toFixed(1) + ' Cr' : n >= 1e5 ? (n / 1e5).toFixed(1) + ' L' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'K' : n.toLocaleString();
}

// Tooltip style
const ts = document.createElement('style');
ts.textContent = `.custom-tooltip{background:rgba(17,24,39,0.95)!important;border:1px solid rgba(59,130,246,0.3)!important;border-radius:8px!important;color:#f0f4ff!important;font-family:Inter,sans-serif!important;padding:8px 12px!important;box-shadow:0 4px 12px rgba(0,0,0,0.3)!important}`;
document.head.appendChild(ts);
