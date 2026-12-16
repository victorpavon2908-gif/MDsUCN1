document.addEventListener('DOMContentLoaded', () => {
    const colors = {
        primary: '#019446',
        secondary: '#111318',
        warning: '#f59e0b',
        danger: '#ef4444',
        info: '#0284c7'
    };

    Chart.defaults.font.family = "'Inter', -apple-system, sans-serif";
    Chart.defaults.color = '#6b7280';
    Chart.defaults.plugins.tooltip.backgroundColor = '#111318';
    Chart.defaults.plugins.tooltip.titleFont = { size: 13, weight: '600' };
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 10;

    // 1. Donut Estados
    const ctxEstado = document.getElementById('estadoChart');
    if (ctxEstado) {
        new Chart(ctxEstado, {
            type: 'doughnut',
            data: {
                labels: estadosLabels,
                datasets: [{
                    data: estadosData,
                    backgroundColor: [colors.warning, colors.primary, colors.info, colors.danger],
                    borderWidth: 3,
                    borderColor: '#ffffff',
                    hoverOffset: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '72%',
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            color: '#4b5563',
                            usePointStyle: true,
                            boxWidth: 8,
                            padding: 18,
                            font: { size: 12, weight: '600' }
                        }
                    }
                }
            }
        });
    }

    // 2. Línea Tendencia 7 Días
    const ctxDias = document.getElementById('diasChart');
    if (ctxDias) {
        const context = ctxDias.getContext('2d');
        const gradient = context.createLinearGradient(0, 0, 0, 250);
        gradient.addColorStop(0, 'rgba(1, 148, 70, 0.22)');
        gradient.addColorStop(1, 'rgba(1, 148, 70, 0.0)');

        new Chart(ctxDias, {
            type: 'line',
            data: {
                labels: diasLabels,
                datasets: [{
                    label: 'Solicitudes',
                    data: diasData,
                    borderColor: colors.primary,
                    borderWidth: 2.5,
                    backgroundColor: gradient,
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: '#ffffff',
                    pointBorderColor: colors.primary,
                    pointBorderWidth: 2.5,
                    pointRadius: 4,
                    pointHoverRadius: 7,
                    pointHoverBackgroundColor: colors.primary,
                    pointHoverBorderColor: '#ffffff'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, ticks: { precision: 0, color: '#6b7280' }, grid: { color: '#f1f5f9' } },
                    x: { ticks: { color: '#6b7280' }, grid: { display: false } }
                },
                plugins: { legend: { display: false } }
            }
        });
    }

    // 3. Top Dispositivos
    const ctxDispositivos = document.getElementById('dispositivosChart');
    if (ctxDispositivos) {
        new Chart(ctxDispositivos, {
            type: 'bar',
            data: {
                labels: dispositivosLabels,
                datasets: [{
                    label: 'Total Préstamos',
                    data: dispositivosData,
                    backgroundColor: ['#111318', '#019446', '#15509c', '#6366f1', '#0d9488'],
                    borderRadius: 8,
                    borderSkipped: false,
                    barThickness: 18
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                scales: {
                    x: { beginAtZero: true, ticks: { precision: 0, color: '#6b7280' }, grid: { color: '#f1f5f9' } },
                    y: { ticks: { color: '#374151' }, grid: { display: false } }
                },
                plugins: { legend: { display: false } }
            }
        });
    }
});
