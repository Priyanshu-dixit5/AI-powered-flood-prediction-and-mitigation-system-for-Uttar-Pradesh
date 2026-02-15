/**
 * Risk Assessment Page JS — District analysis, impact, mitigation
 */
let districtsData = [];

document.addEventListener('DOMContentLoaded', async () => {
    await loadDistricts();

    const params = new URLSearchParams(window.location.search);
    const preselect = params.get('district');
    if (preselect) {
        document.getElementById('risk-district-select').value = preselect;
        showDistrict(preselect);
    }
});

async function loadDistricts() {
    const res = await fetch('/api/districts');
    const data = await res.json();
    districtsData = data.districts;

    const ns = document.getElementById('nav-season');
    if (ns) ns.textContent = data.season || '--';

    const sel = document.getElementById('risk-district-select');
    districtsData.forEach(d => {
        const opt = document.createElement('option');
        opt.value = d.name;
        opt.textContent = `${d.name} — ${d.current_risk_label}`;
        sel.appendChild(opt);
    });

    sel.addEventListener('change', () => {
        if (sel.value) showDistrict(sel.value);
    });

    document.getElementById('run-analysis-btn').addEventListener('click', runAnalysis);
}

function showDistrict(name) {
    const d = districtsData.find(x => x.name === name);
    if (!d) return;

    document.getElementById('risk-empty').style.display = 'none';
    document.getElementById('risk-content').style.display = 'block';
    document.getElementById('run-analysis-btn').disabled = false;

    document.getElementById('risk-current').textContent = (d.current_risk * 100).toFixed(1) + '%';
    document.getElementById('risk-current').style.color = getRiskColor(d.current_risk);
    document.getElementById('risk-monsoon').textContent = (d.risk_score * 100).toFixed(0) + '%';
    document.getElementById('risk-population').textContent = formatNumber(d.population);
    document.getElementById('risk-area').textContent = d.area_km2.toLocaleString();
    document.getElementById('risk-flood-pct').textContent = d.flood_prone_area_pct + '%';
    document.getElementById('risk-elevation').textContent = d.elevation_m;

    document.getElementById('risk-rivers').innerHTML = d.rivers.map(r => `<span class="river-tag">🏞️ ${r}</span>`).join('');
    document.getElementById('risk-cause').textContent = d.primary_cause;
    document.getElementById('risk-rainfall').textContent = d.avg_annual_rainfall_mm + ' mm/year';
}

async function runAnalysis() {
    const name = document.getElementById('risk-district-select').value;
    if (!name) return;

    const overlay = document.getElementById('loading-overlay');
    overlay.classList.remove('hidden');
    document.getElementById('loading-title').textContent = `Analyzing ${name}...`;

    try {
        const res = await fetch(`/api/analyze/${encodeURIComponent(name)}`);
        const data = await res.json();

        if (data.status === 'success') {
            const results = data.data || data;

            // Impact
            const strat = results.strategist;
            if (strat?.impact_report) {
                const s = strat.impact_report.summary || {};
                document.getElementById('impact-buildings').textContent = (s.affected_buildings || 0).toLocaleString();
                document.getElementById('impact-population').textContent = formatNumber(s.estimated_affected_population || 0);
                document.getElementById('impact-damage').textContent = (strat.impact_report.damage_assessment?.estimated_damage_inr_crore || 0).toFixed(1) + ' Cr';

                // Mitigation
                if (strat.impact_report.mitigation) {
                    renderMitigation(strat.impact_report.mitigation);
                }
            }
        }
    } catch (e) { console.error('Analysis failed:', e); }

    overlay.classList.add('hidden');
}

function renderMitigation(strategies) {
    const list = document.getElementById('mitigation-list');
    list.innerHTML = strategies.strategies.map((s, i) => `
        <div class="mitigation-card ${i === 0 ? 'expanded' : ''}" onclick="this.classList.toggle('expanded')">
            <div class="mitigation-header">
                <span class="mitigation-title">${s.category}</span>
                <span class="mitigation-priority priority-${s.priority}">${s.priority}</span>
            </div>
            <div class="mitigation-actions">
                ${s.actions.map(a => `<div class="mitigation-action">${a}</div>`).join('')}
            </div>
        </div>
    `).join('');
}

function getRiskColor(s) {
    return s >= 0.9 ? '#ff0000' : s >= 0.8 ? '#ff4500' : s >= 0.7 ? '#ff8c00' : s >= 0.5 ? '#ffd700' : s >= 0.3 ? '#32cd32' : '#00ced1';
}

function formatNumber(n) {
    return n >= 1e7 ? (n / 1e7).toFixed(1) + ' Cr' : n >= 1e5 ? (n / 1e5).toFixed(1) + ' L' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'K' : n.toLocaleString();
}
