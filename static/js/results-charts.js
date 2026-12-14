(function () {
    const payload = document.getElementById('voter-results-data');
    if (!payload || typeof Chart === 'undefined') return;

    const results = JSON.parse(payload.textContent);
    Object.entries(results).forEach(([seatKey, data]) => {
        if (!data || !data.candidates || data.candidates.length === 0) return;

        const votesCanvas = document.getElementById(`${seatKey}-votes-chart`);
        const shareCanvas = document.getElementById(`${seatKey}-share-chart`);
        const labels = data.candidates.map((row) => row.name);
        const voteValues = data.candidates.map((row) => row.votes);
        const shareValues = data.candidates.map((row) => row.vote_share);
        const palette = ['#176b45', '#d2a53b', '#456b8a', '#b45e4a', '#6c7c59', '#8a6d91'];

        if (votesCanvas) {
            new Chart(votesCanvas, {
                type: 'bar',
                data: {
                    labels,
                    datasets: [{ label: 'Votes', data: voteValues, backgroundColor: '#278454', borderRadius: 4 }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
                },
            });
        }

        if (shareCanvas) {
            new Chart(shareCanvas, {
                type: 'doughnut',
                data: {
                    labels,
                    datasets: [{ data: shareValues, backgroundColor: labels.map((_, index) => palette[index % palette.length]) }],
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
