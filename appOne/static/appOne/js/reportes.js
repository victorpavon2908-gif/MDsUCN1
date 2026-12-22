function parseChartData(element, attribute) {
    if (!element) return [];
    try {
        const parsed = JSON.parse(element.dataset[attribute] || '[]');
        if (!Array.isArray(parsed)) throw new TypeError('Se esperaba una lista de datos.');
        return parsed;
    } catch (error) {
        console.error(`No se pudieron leer los datos del gráfico (${attribute}).`, error);
        return [];
    }
}

function renderChart(element, options) {
    if (!element) return;
    if (!window.ApexCharts) {
        console.error('ApexCharts no está disponible; no se puede mostrar el gráfico.');
        element.textContent = 'No se pudo cargar el gráfico. Recarga la página.';
        return;
    }

    const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const chartOptions = { ...options, chart: { fontFamily: 'Manrope, sans-serif', foreColor: '#667789', ...options.chart, animations: { enabled: !reduced, speed: 650, ...(options.chart && options.chart.animations ? options.chart.animations : {}) } }, tooltip: { theme: 'light', ...(options.tooltip || {}) }, grid: { borderColor: '#e8edf2', strokeDashArray: 4, ...(options.grid || {}) } };
    new ApexCharts(element, chartOptions).render().catch(error => {
        console.error('No se pudo renderizar un gráfico de reportes.', error);
        element.textContent = 'No se pudo cargar el gráfico.';
    });
}

document.addEventListener('DOMContentLoaded', () => {
    const statusVisual = document.getElementById('statusVisual');
    if (statusVisual) {
        const labels = parseChartData(statusVisual, 'labels');
        const values = parseChartData(statusVisual, 'values').map(Number);
        const total = values.reduce((sum, value) => sum + value, 0);
        const colors = ['#08783f', '#15324a', '#2f6690', '#c7a86b', '#c45b52'];
        const chartElement = document.getElementById('statusChart');
        const list = document.getElementById('statusList');
        renderChart(chartElement, {
            chart: {
                type: 'donut',
                height: 280,
                animations: { speed: 700 },
                toolbar: { show: false },
                fontFamily: 'Manrope, sans-serif',
                dropShadow: { enabled: false }
            },
            series: values,
            labels,
            colors: labels.map((_, index) => colors[index % colors.length]),
            stroke: { width: 4, colors: ['#ffffff'] },
            plotOptions: {
                pie: {
                    expandOnClick: true,
                    donut: {
                        size: '56%',
                        labels: {
                            show: true,
                            name: { show: false },
                            value: { show: false },
                            total: {
                                show: true,
                                label: 'Préstamos',
                                color: '#718078',
                                fontSize: '12px',
                                fontWeight: 600,
                                formatter: () => new Intl.NumberFormat('es-NI').format(total)
                            }
                        }
                    }
                }
            },
            dataLabels: { enabled: false },
            legend: { show: false },
            tooltip: {
                y: { formatter: value => `${value} préstamo${value === 1 ? '' : 's'}` }
            },
            noData: { text: 'Sin préstamos registrados' },
            states: {
                hover: { filter: { type: 'lighten', value: 0.06 } },
                active: { filter: { type: 'none' } }
            }
        });

        if (list) {
            list.replaceChildren();
            labels.forEach((label, index) => {
                const item = document.createElement('div');
                item.className = 'status-list-item';
                const marker = document.createElement('span');
                marker.className = 'status-list-marker';
                marker.style.backgroundColor = colors[index % colors.length];
                const text = document.createElement('span');
                text.textContent = String(label);
                const count = document.createElement('strong');
                count.textContent = new Intl.NumberFormat('es-NI').format(values[index] || 0);
                item.append(marker, text, count);
                list.appendChild(item);
            });
        }
    }

    const trend = document.getElementById('trendChart');
    if (trend) {
        const labels = parseChartData(trend, 'labels');
        const values = parseChartData(trend, 'values').map(Number);
        if (values.length === 0 || values.every(value => value === 0)) {
            trend.classList.add('chart-empty-state');
            trend.setAttribute('role', 'status');
            trend.textContent = 'Sin préstamos registrados en las últimas 12 semanas.';
        } else renderChart(trend, {
            chart: {
                type: 'area',
                height: 280,
                toolbar: { show: true, tools: { download: true, selection: false, zoom: false, zoomin: false, zoomout: false, pan: false, reset: false } },
                fontFamily: 'Manrope, sans-serif',
                animations: { speed: 700 },
                dropShadow: { enabled: false }
            },
            series: [{ name: 'Préstamos', data: values }],
            colors: ['#08783f'],
            stroke: { curve: 'smooth', width: 4, lineCap: 'round' },
            markers: {
                size: 5,
                colors: ['#ffffff'],
                strokeColors: '#08783f',
                strokeWidth: 3,
                hover: { size: 7 }
            },
            dataLabels: { enabled: false },
            fill: {
                type: 'gradient',
                gradient: {
                    shade: 'light',
                    type: 'vertical',
                    shadeIntensity: 0.2,
                    gradientToColors: ['#8bc9a8'],
                    opacityFrom: 0.34,
                    opacityTo: 0.03,
                    stops: [0, 100]
                }
            },
            grid: { borderColor: '#e8edf4', strokeDashArray: 4, padding: { top: 8, left: 12, right: 12 } },
            xaxis: {
                categories: labels,
                axisBorder: { show: false },
                axisTicks: { show: false },
                labels: { style: { colors: '#7c8798', fontSize: '10px', fontWeight: 600 } }
            },
            yaxis: {
                min: 0,
                forceNiceScale: true,
                tickAmount: 4,
                labels: { style: { colors: '#9aa4b3', fontSize: '10px' } }
            },
            tooltip: { y: { formatter: value => `${value} préstamo${value === 1 ? '' : 's'}` } },
            noData: { text: 'Sin actividad en este período' }
        });
    }

    const ranking = document.getElementById('deviceRanking');
    if (ranking) {
        const labels = parseChartData(ranking, 'labels');
        const values = parseChartData(ranking, 'values').map(Number);
        if (labels.length === 0 || values.every(value => value === 0)) {
            ranking.classList.add('chart-empty-state');
            ranking.setAttribute('role', 'status');
            ranking.textContent = 'Aún no hay solicitudes de préstamo por equipo.';
        } else renderChart(ranking, {
            chart: {
                type: 'bar',
                height: Math.max(210, labels.length * 58),
                toolbar: { show: true, tools: { download: true, selection: false, zoom: false, zoomin: false, zoomout: false, pan: false, reset: false } },
                fontFamily: 'Manrope, sans-serif',
                animations: { speed: 700 }
            },
            series: [{ name: 'Solicitudes', data: values }],
            colors: ['#408cff', '#665cff', '#20c6cc', '#a06bff', '#ff9b42'],
            plotOptions: {
                bar: {
                    horizontal: true,
                    borderRadius: 10,
                    barHeight: '60%',
                    distributed: true,
                    dataLabels: { position: 'top' }
                }
            },
            dataLabels: {
                enabled: true,
                textAnchor: 'start',
                offsetX: 10,
                style: { colors: ['#40534a'], fontSize: '11px', fontWeight: 700 },
                background: { enabled: false }
            },
            xaxis: {
                categories: labels,
                min: 0,
                forceNiceScale: true,
                labels: { style: { colors: '#9aa69f', fontSize: '10px' } },
                axisBorder: { show: false },
                axisTicks: { show: false }
            },
            yaxis: {
                labels: {
                    maxWidth: 210,
                    style: { colors: '#52635b', fontSize: '11px', fontWeight: 600 }
                }
            },
            grid: { borderColor: '#e8eeea', strokeDashArray: 4, padding: { left: 8, right: 28 } },
            legend: { show: false },
            tooltip: { y: { formatter: value => `${value} solicitud${value === 1 ? '' : 'es'}` } },
            noData: { text: 'Sin solicitudes registradas' }
        });
    }

    const search = document.getElementById('auditSearch');
    const actionFilter = document.getElementById('auditActionFilter');
    const table = document.getElementById('tablaAuditoria');
    if (search && actionFilter && table) {
        function filterRows() {
            const query = search.value.trim().toLocaleLowerCase('es');
            const action = actionFilter.value.toLocaleLowerCase('es');
            table.querySelectorAll('tbody tr').forEach(row => {
                if (row.querySelectorAll('td').length < 7) return;
                const text = row.innerText.toLocaleLowerCase('es');
                const badge = row.querySelector('.audit-badge');
                const rowAction = badge ? badge.innerText.trim().toLocaleLowerCase('es') : '';
                row.hidden = (query && !text.includes(query)) || (action && rowAction !== action);
            });
        }
        search.addEventListener('input', filterRows);
        actionFilter.addEventListener('change', filterRows);
    }
});

async function exportarAuditoriaExcel() {
    if (!window.ExcelJS) {
        window.MDsUI?.toast({ type: 'error', message: 'No fue posible cargar el exportador.' });
        return;
    }
    try {
        const workbook = new ExcelJS.Workbook();
        const sheet = workbook.addWorksheet('Auditoría');
        sheet.columns = [
            { header: 'Fecha', key: 'fecha', width: 22 },
            { header: 'Usuario', key: 'usuario', width: 28 },
            { header: 'Acción', key: 'accion', width: 16 },
            { header: 'Módulo', key: 'modulo', width: 22 },
            { header: 'Registro', key: 'registro', width: 12 },
            { header: 'Detalles', key: 'detalles', width: 48 },
            { header: 'IP', key: 'ip', width: 18 },
        ];
        sheet.getRow(1).font = { bold: true, color: { argb: 'FFFFFFFF' } };
        sheet.getRow(1).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF11243A' } };

        const table = document.getElementById('tablaAuditoria');
        table.querySelectorAll('tbody tr').forEach(row => {
            const cells = row.querySelectorAll('td');
            if (cells.length !== 7) return;
            sheet.addRow({
                fecha: cells[0].innerText.trim(),
                usuario: cells[1].innerText.trim(),
                accion: cells[2].innerText.trim(),
                modulo: cells[3].innerText.trim(),
                registro: cells[4].innerText.trim(),
                detalles: cells[5].innerText.trim(),
                ip: cells[6].innerText.trim(),
            });
        });

        const buffer = await workbook.xlsx.writeBuffer();
        const blob = new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = `auditoria_${new Date().toISOString().slice(0, 10)}.xlsx`;
        link.click();
        URL.revokeObjectURL(link.href);
        window.MDsUI?.toast({ type: 'success', title: 'Exportación lista', message: 'Archivo Excel generado.' });
    } catch (error) {
        window.MDsUI?.toast({ type: 'error', message: 'No fue posible generar el archivo.' });
    }
}
