/**
 * Alerts Page JS — Full alerts list with summary
 */
document.addEventListener('DOMContentLoaded', loadAlerts);

async function loadAlerts() {
    const res = await fetch('/api/alerts');
    const data = await res.json();

    // Season
    const ns = document.getElementById('nav-season');
    if (ns) ns.textContent = data.season || '--';
    document.getElementById('alert-season').textContent = data.season || '--';

    const alerts = data.alerts || [];

    // Counts
    const reds = alerts.filter(a => a.level === 'RED').length;
    const oranges = alerts.filter(a => a.level === 'ORANGE').length;
    const yellows = alerts.filter(a => a.level === 'YELLOW').length;
    const greens = alerts.filter(a => a.level === 'GREEN').length;

    document.getElementById('red-count').textContent = reds;
    document.getElementById('orange-count').textContent = oranges;
    document.getElementById('yellow-count').textContent = yellows;
    document.getElementById('green-count').textContent = greens;

    // Full list
    const list = document.getElementById('alerts-full-list');
    list.innerHTML = alerts.map(a => {
        const riskPct = (a.risk_score * 100).toFixed(1);
        return `
        <div class="alert-full-card alert-${a.level}">
            <div class="afc-left">
                <div class="afc-icon">${a.icon}</div>
                <div class="afc-level-badge level-${a.level}">${a.level}</div>
            </div>
            <div class="afc-content">
                <div class="afc-header">
                    <h3>${a.district}</h3>
                    <span class="afc-risk" style="color:${getRiskColor(a.risk_score)}">${riskPct}%</span>
                </div>
                <p class="afc-message">${a.message}</p>
                <div class="afc-metrics">
                    ${a.recent_rainfall_mm !== undefined ? `<span>🌧️ Rain: ${a.recent_rainfall_mm}mm</span>` : ''}
                    ${a.river_level_m !== undefined ? `<span>🌊 River: ${a.river_level_m}m</span>` : ''}
                    ${a.danger_level_m !== undefined ? `<span>⚠️ Danger: ${a.danger_level_m}m</span>` : ''}
                </div>
                <div class="afc-footer">
                    <span class="afc-time">${a.last_updated || ''}</span>
                    <a href="/risk?district=${encodeURIComponent(a.district)}" class="afc-link">View Full Analysis →</a>
                </div>
            </div>
        </div>`;
    }).join('');
}

function getRiskColor(s) {
    return s >= 0.9 ? '#ff0000' : s >= 0.8 ? '#ff4500' : s >= 0.7 ? '#ff8c00' : s >= 0.5 ? '#ffd700' : s >= 0.3 ? '#32cd32' : '#00ced1';
}
