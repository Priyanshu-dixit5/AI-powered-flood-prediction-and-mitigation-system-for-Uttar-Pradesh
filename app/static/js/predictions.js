/**
 * Predictions Page JS — Forecast Charts + Rainfall
 */
let predictionChart = null, rainfallChart = null;
let districtsData = [];

document.addEventListener('DOMContentLoaded', async () => {
    await loadDistricts();

    // Auto-select from URL param
    const params = new URLSearchParams(window.location.search);
    const preselect = params.get('district');
    if (preselect) {
        document.getElementById('pred-district-select').value = preselect;
        loadPredictions(preselect);
        loadRainfall(preselect);
    }
});

async function loadDistricts() {
    const res = await fetch('/api/districts');
    const data = await res.json();
    districtsData = data.districts;

    const sel = document.getElementById('pred-district-select');
    districtsData.forEach(d => {
        const opt = document.createElement('option');
        opt.value = d.name;
        opt.textContent = `${d.name} — ${d.current_risk_label} (${(d.current_risk * 100).toFixed(0)}%)`;
        sel.appendChild(opt);
    });

    sel.addEventListener('change', () => {
        if (sel.value) {
            loadPredictions(sel.value);
            loadRainfall(sel.value);
        }
    });

    // Season
    const sp = document.getElementById('pred-season');
    if (sp && data.season) sp.textContent = data.season;
    const ns = document.getElementById('nav-season');
    if (ns) ns.textContent = data.season || '--';
}

async function loadPredictions(name) {
    document.getElementById('pred-chart-label').textContent = name;

    const res = await fetch(`/api/predictions/${encodeURIComponent(name)}`);
    const data = await res.json();
    const preds = data.predictions;
    const daily = preds.daily_predictions || [];

    // Chart
    const ctx = document.getElementById('prediction-chart').getContext('2d');
    if (predictionChart) predictionChart.destroy();

    const labels = daily.map(p => p.day_label || new Date(p.date).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' }));
    const probs = daily.map(p => (p.flood_probability * 100).toFixed(1));
    const colors = daily.map(p => {
        const v = p.flood_probability;
        return v > 0.8 ? '#ef4444' : v > 0.6 ? '#f97316' : v > 0.4 ? '#f59e0b' : v > 0.2 ? '#10b981' : '#06b6d4';
    });

    predictionChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels,
            datasets: [{
                label: 'Flood Probability (%)',
                data: probs,
                backgroundColor: colors.map(c => c + '80'),
                borderColor: colors,
                borderWidth: 2,
                borderRadius: 8,
                maxBarThickness: 50
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            animation: { duration: 800, easing: 'easeOutQuart' },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(17,24,39,0.95)', titleColor: '#f0f4ff', bodyColor: '#94a3b8',
                    borderColor: 'rgba(59,130,246,0.3)', borderWidth: 1, padding: 10, cornerRadius: 8,
                    callbacks: {
                        title: ctx => `Forecast: ${ctx[0].label}`,
                        label: ctx => {
                            const pred = daily[ctx.dataIndex];
                            return [`Risk: ${ctx.parsed.y}%`, `Level: ${pred.risk_level}`, `Date: ${pred.date}`];
                        }
                    }
                }
            },
            scales: {
                x: { grid: { display: false }, ticks: { color: '#64748b', font: { size: 11, weight: '500' } } },
                y: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#64748b', callback: v => v + '%' }, min: 0, max: 100, title: { display: true, text: 'Flood Probability (%)', color: '#64748b', font: { size: 11 } } }
            }
        }
    });

    // Table
    const panel = document.getElementById('forecast-table-panel');
    panel.style.display = 'block';
    const tbody = document.getElementById('forecast-table-body');
    tbody.innerHTML = daily.map(p => `
        <tr>
            <td>${p.date}</td>
            <td>${p.day_label || '--'}</td>
            <td><span style="color:${p.flood_probability > 0.5 ? '#ef4444' : p.flood_probability > 0.2 ? '#f59e0b' : '#10b981'};font-weight:700">${(p.flood_probability * 100).toFixed(1)}%</span></td>
            <td>${p.risk_level}</td>
            <td>${p.method}</td>
        </tr>
    `).join('');

    const meta = document.getElementById('forecast-meta');
    meta.innerHTML = `
        <span>Model: <strong>${preds.model}</strong></span>
        <span>Current Risk: <strong>${(preds.current_risk * 100).toFixed(1)}%</strong></span>
        <span>Trend: <strong>${preds.trend}</strong></span>
        ${preds.season ? `<span>Season: <strong>${preds.season}</strong></span>` : ''}
    `;
}

async function loadRainfall(name) {
    document.getElementById('rain-chart-label').textContent = name;

    const res = await fetch(`/api/rainfall/${encodeURIComponent(name)}`);
    const data = await res.json();
    if (data.status !== 'success') return;

    const chartData = data.chart_data;
    const ctx = document.getElementById('rainfall-chart').getContext('2d');
    if (rainfallChart) rainfallChart.destroy();

    const datasets = [];
    for (const [year, yearData] of Object.entries(chartData.datasets)) {
        const rd = yearData.rainfall;
        datasets.push({
            label: rd.label, data: rd.data,
            borderColor: rd.borderColor, backgroundColor: rd.backgroundColor,
            borderWidth: 2, borderDash: rd.borderDash || [],
            fill: false, tension: 0.4, pointRadius: 3, pointHoverRadius: 6,
            pointBackgroundColor: rd.borderColor, pointBorderColor: 'rgba(255,255,255,0.8)', pointBorderWidth: 1
        });
    }

    rainfallChart = new Chart(ctx, {
        type: 'line',
        data: { labels: chartData.labels, datasets },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { position: 'bottom', labels: { color: '#94a3b8', font: { size: 10 }, padding: 10, usePointStyle: true } },
                tooltip: {
                    backgroundColor: 'rgba(17,24,39,0.95)', titleColor: '#f0f4ff', bodyColor: '#94a3b8',
                    borderColor: 'rgba(59,130,246,0.3)', borderWidth: 1, padding: 10, cornerRadius: 8,
                    callbacks: { label: ctx => `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)} mm` }
                }
            },
            scales: {
                x: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#64748b', font: { size: 10 } } },
                y: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#64748b', callback: v => v + ' mm' }, title: { display: true, text: 'Rainfall (mm)', color: '#64748b', font: { size: 11 } } }
            }
        }
    });
}
