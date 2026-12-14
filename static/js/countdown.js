(function () {
    const container = document.getElementById('countdown-container');
    const timer = document.getElementById('countdown-timer');
    if (!container || !timer) return;

    window.__countdownManaged = true;
    const endTime = new Date(container.dataset.endTime).getTime();
    if (!Number.isFinite(endTime)) return;

    let intervalId;
    let hasReloaded = false;

    function updateCountdown() {
        const remainingMs = endTime - Date.now();
        if (remainingMs <= 0) {
            timer.textContent = '00:00:00';
            if (!hasReloaded) {
                hasReloaded = true;
                window.clearInterval(intervalId);
                window.location.reload();
            }
            return;
        }

        const totalSeconds = Math.floor(remainingMs / 1000);
        const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, '0');
        const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, '0');
        const seconds = String(totalSeconds % 60).padStart(2, '0');
        timer.textContent = `${hours}:${minutes}:${seconds}`;
    }

    updateCountdown();
    if (endTime > Date.now()) {
        intervalId = window.setInterval(updateCountdown, 1000);
    }
})();
