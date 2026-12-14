(function () {
    const payload = document.getElementById('admin-results-data');
    if (!payload) return;

    const data = JSON.parse(payload.textContent);
    const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
    const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

    function activateTab(tab, moveFocus) {
        tabs.forEach((item) => {
            const selected = item === tab;
            item.setAttribute('aria-selected', String(selected));
            item.tabIndex = selected ? 0 : -1;
        });
        panels.forEach((panel) => {
            panel.hidden = panel.id !== tab.getAttribute('aria-controls');
        });
        if (moveFocus) tab.focus();
    }

    tabs.forEach((tab, index) => {
        tab.addEventListener('click', () => activateTab(tab, false));
        tab.addEventListener('keydown', (event) => {
            let nextIndex = null;
            if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
            if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
            if (event.key === 'Home') nextIndex = 0;
            if (event.key === 'End') nextIndex = tabs.length - 1;
            if (nextIndex !== null) {
                event.preventDefault();
                activateTab(tabs[nextIndex], true);
            }
        });
    });

    const palette = ['#0B6B3A', '#2563EB', '#DC2626', '#F59E0B', '#64748B', '#C9A227'];
    const instances = [];

    function renderCharts() {
        instances.forEach((chart) => chart.destroy());
        instances.length = 0;

        const styles = getComputedStyle(document.documentElement);
        const textColor = styles.getPropertyValue('--color-slate-500').trim() || '#64748B';
        const gridColor = styles.getPropertyValue('--color-border').trim() || '#E2E8F0';

        Object.entries(data).forEach(([key, assembly]) => {
            const parties = assembly.parties || [];
            if (!parties.length || typeof Chart === 'undefined') return;
            const labels = parties.map((party) => party.name);
            const colors = labels.map((_, index) => palette[index % palette.length]);

            const votesCanvas = document.getElementById(`${key}-party-votes`);
            if (votesCanvas) {
                instances.push(new Chart(votesCanvas, {
                    type: 'bar',
                    data: {
                        labels,
                        datasets: [{ label: 'Popular votes', data: parties.map((party) => party.votes), backgroundColor: colors, borderRadius: 6 }],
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

            const seatsCanvas = document.getElementById(`${key}-party-seats`);
            if (seatsCanvas) {
                instances.push(new Chart(seatsCanvas, {
                    type: 'doughnut',
                    data: {
                        labels,
                        datasets: [{ data: parties.map((party) => party.seats), backgroundColor: colors, borderWidth: 0 }],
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
