(function () {
    const payload = document.getElementById('voter-results-data');
    if (!payload || typeof Chart === 'undefined') return;

    const results = JSON.parse(payload.textContent);
    const palette = ['#0B6B3A', '#2563EB', '#DC2626', '#F59E0B', '#64748B', '#C9A227'];
    const instances = [];

    function renderCharts() {
        instances.forEach((chart) => chart.destroy());
        instances.length = 0;

        const styles = getComputedStyle(document.documentElement);
        const textColor = styles.getPropertyValue('--color-slate-500').trim() || '#64748B';
        const gridColor = styles.getPropertyValue('--color-border').trim() || '#E2E8F0';

        Object.entries(results).forEach(([seatKey, data]) => {
            if (!data || !data.candidates || data.candidates.length === 0) return;

            const votesCanvas = document.getElementById(`${seatKey}-votes-chart`);
            const shareCanvas = document.getElementById(`${seatKey}-share-chart`);
            const labels = data.candidates.map((row) => row.name);
            const voteValues = data.candidates.map((row) => row.votes);
            const shareValues = data.candidates.map((row) => row.vote_share);
            const colors = labels.map((_, index) => palette[index % palette.length]);

            if (votesCanvas) {
                instances.push(new Chart(votesCanvas, {
                    type: 'bar',
                    data: {
                        labels,
                        datasets: [{ label: 'Votes', data: voteValues, backgroundColor: colors, borderRadius: 6 }],
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { display: false } },
                        scales: {
                            x: { ticks: { color: textColor }, grid: { display: false } },
                            y: { beginAtZero: true, ticks: { precision: 0, color: textColor }, grid: { color: gridColor } },
                        },
                    },
                }));
            }

            if (shareCanvas) {
                instances.push(new Chart(shareCanvas, {
                    type: 'doughnut',
                    data: {
                        labels,
                        datasets: [{ data: shareValues, backgroundColor: colors, borderWidth: 0 }],
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { position: 'bottom', labels: { color: textColor } } },
                    },
                }));
            }
        });
    }

    renderCharts();
    window.addEventListener('themechange', renderCharts);
})();
