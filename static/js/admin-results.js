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

    const palette = ['#176b45', '#d2a53b', '#456b8a', '#b45e4a', '#6c7c59', '#8a6d91'];
    Object.entries(data).forEach(([key, assembly]) => {
        const parties = assembly.parties || [];
        if (!parties.length || typeof Chart === 'undefined') return;
        const labels = parties.map((party) => party.name);
        const colors = labels.map((_, index) => palette[index % palette.length]);

        const votesCanvas = document.getElementById(`${key}-party-votes`);
        if (votesCanvas) {
            new Chart(votesCanvas, {
                type: 'bar',
                data: {
                    labels,
                    datasets: [{ label: 'Popular votes', data: parties.map((party) => party.votes), backgroundColor: colors, borderRadius: 4 }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
                },
            });
        }

        const seatsCanvas = document.getElementById(`${key}-party-seats`);
        if (seatsCanvas) {
            new Chart(seatsCanvas, {
                type: 'doughnut',
                data: {
                    labels,
                    datasets: [{ data: parties.map((party) => party.seats), backgroundColor: colors }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: 'bottom' } },
                },
            });
        }
    });
})();
