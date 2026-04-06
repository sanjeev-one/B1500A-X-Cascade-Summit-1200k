/* ==========================================================================
   B1500A Test Suite Dashboard — Client-side logic
   ========================================================================== */

(function () {
    'use strict';

    // ── State ──────────────────────────────────────────────────────────────
    const gridRows = CONFIG.grid.rows;
    const gridCols = CONFIG.grid.cols;
    let gridState = {};
    let activeDevice = null;
    let ivChart = null;
    let recoveryChart = null;
    let cvChart = null;

    // ── Socket.IO ──────────────────────────────────────────────────────────
    const socket = io();

    socket.on('connect', () => {
        document.getElementById('connection-status').className = 'status-dot connected';
        document.getElementById('connection-text').textContent = 'Connected';
        addLog('Connected to server', 'success');
    });

    socket.on('disconnect', () => {
        document.getElementById('connection-status').className = 'status-dot disconnected';
        document.getElementById('connection-text').textContent = 'Disconnected';
        addLog('Disconnected from server', 'error');
    });

    // ── Event Handlers ─────────────────────────────────────────────────────

    socket.on('state_update', (data) => {
        if (data.grid) updateGrid(data.grid);
        if (data.state) updateState(data.state);
    });

    socket.on('instruments_connected', () => {
        addLog('Instruments connected', 'success');
    });

    socket.on('phase_start', (data) => {
        setActivePhase(data.phase);
        addLog(`Phase started: ${formatPhase(data.phase)}`, 'phase');
    });

    socket.on('phase_complete', (data) => {
        setCompletePhase(data.phase);
        addLog(`Phase complete: ${formatPhase(data.phase)}`, 'success');
    });

    socket.on('chip_scan_start', (data) => {
        addLog(`Chip scan: scanning ${data.total} devices on ${data.rows}×${data.cols} grid`, 'phase');
    });

    socket.on('chip_scan_device', (data) => {
        setActiveCell(data.row, data.col);
        updateProgress(data.progress, data.total, `Scanning (${data.row},${data.col})`);
    });

    socket.on('chip_scan_result', (data) => {
        setCellStatus(data.row, data.col, data.status);
        const r = data.resistance ? ` R=${data.resistance.toFixed(1)}Ω` : '';
        addLog(`(${data.row},${data.col}): ${data.status}${r}`, data.status === 'working' ? 'success' : 'warn');
    });

    socket.on('chip_scan_complete', (data) => {
        updateGridStats(data.working, data.failed, data.total);
        addLog(`Chip scan done: ${data.working} working / ${data.failed} failed (${data.yield_pct.toFixed(1)}% yield)`, 'success');
        clearActiveCell();
    });

    socket.on('test_device_start', (data) => {
        setActiveCell(data.row, data.col);
        updateProgress(data.progress, data.total, `${data.test} (${data.row},${data.col})`);
    });

    socket.on('test_device_complete', (data) => {
        clearActiveCell();
        addLog(`${data.test} (${data.row},${data.col}): OK`, 'info');
    });

    socket.on('test_device_error', (data) => {
        addLog(`${data.test} (${data.row},${data.col}): ${data.error}`, 'error');
    });

    socket.on('test_start', (data) => {
        addLog(`${data.test}: running on ${data.total_devices} devices`, 'phase');
    });

    socket.on('test_complete', (data) => {
        addLog(`${data.test}: completed ${data.results_count} devices`, 'success');
    });

    // Live chart data
    socket.on('id_vg_trace', (data) => {
        addIdVgTrace(data);
    });

    socket.on('id_recovery_baseline', (data) => {
        addRecoveryTrace(data, 'Baseline');
    });

    socket.on('id_recovery_trace', (data) => {
        addRecoveryTrace(data, `Cycle ${data.cycle}`);
    });

    socket.on('cv_result', (data) => {
        addCVTrace(data);
    });

    socket.on('run_complete', () => {
        addLog('Test suite completed successfully', 'success');
        enableButtons();
        updateProgress(100, 100, 'Complete');
    });

    socket.on('run_error', (data) => {
        addLog(`Error: ${data.error}`, 'error');
        enableButtons();
    });

    // ── Grid ───────────────────────────────────────────────────────────────

    function buildGrid() {
        const container = document.getElementById('chip-grid');
        container.style.gridTemplateColumns = `repeat(${gridCols}, 1fr)`;
        container.innerHTML = '';

        for (let r = 0; r < gridRows; r++) {
            for (let c = 0; c < gridCols; c++) {
                const cell = document.createElement('div');
                cell.className = 'grid-cell untested';
                cell.id = `cell-${r}-${c}`;
                cell.title = `(${r}, ${c})`;
                container.appendChild(cell);
                gridState[`${r},${c}`] = 'untested';
            }
        }
    }

    function setCellStatus(row, col, status) {
        const cell = document.getElementById(`cell-${row}-${col}`);
        if (cell) {
            cell.className = `grid-cell ${status}`;
            gridState[`${row},${col}`] = status;
        }
    }

    function setActiveCell(row, col) {
        clearActiveCell();
        const cell = document.getElementById(`cell-${row}-${col}`);
        if (cell) {
            cell.classList.add('active');
            activeDevice = { row, col };
        }
    }

    function clearActiveCell() {
        if (activeDevice) {
            const cell = document.getElementById(`cell-${activeDevice.row}-${activeDevice.col}`);
            if (cell) {
                cell.classList.remove('active');
                const st = gridState[`${activeDevice.row},${activeDevice.col}`] || 'untested';
                cell.className = `grid-cell ${st}`;
            }
            activeDevice = null;
        }
    }

    function updateGrid(gridData) {
        if (!gridData.devices) return;
        for (const [key, dev] of Object.entries(gridData.devices)) {
            setCellStatus(dev.row, dev.col, dev.status);
        }
    }

    function updateGridStats(working, failed, total) {
        document.getElementById('grid-stats').textContent =
            `${working}/${total} working (${(100 * working / total).toFixed(0)}%)`;
    }

    // ── Flow Indicator ─────────────────────────────────────────────────────

    const phaseMap = {
        'chip_scan': 'flow-chip-scan',
        'id_vg': 'flow-id-vg',
        'id_recovery': 'flow-id-recovery',
        'cv': 'flow-cv',
    };

    function setActivePhase(phase) {
        document.querySelectorAll('.flow-step').forEach(s => s.classList.remove('active'));
        const el = document.getElementById(phaseMap[phase]);
        if (el) el.classList.add('active');
        document.getElementById('current-phase').textContent = formatPhase(phase);
    }

    function setCompletePhase(phase) {
        const el = document.getElementById(phaseMap[phase]);
        if (el) {
            el.classList.remove('active');
            el.classList.add('complete');
        }
    }

    function formatPhase(phase) {
        const names = {
            'chip_scan': 'Chip Scan',
            'id_vg': 'Id-Vg',
            'id_recovery': 'Id Recovery',
            'cv': 'CV',
            'idle': 'Idle',
            'complete': 'Complete',
            'error': 'Error',
        };
        return names[phase] || phase;
    }

    // ── Progress ───────────────────────────────────────────────────────────

    function updateProgress(current, total, label) {
        const pct = total > 0 ? (current / total * 100) : 0;
        document.getElementById('progress-bar').style.width = `${pct}%`;
        document.getElementById('progress-text').textContent = `${label} — ${current}/${total}`;
    }

    function updateState(state) {
        if (state.phase) {
            document.getElementById('current-phase').textContent = formatPhase(state.phase);
        }
        if (state.elapsed_s) {
            const m = Math.floor(state.elapsed_s / 60);
            const s = Math.floor(state.elapsed_s % 60);
            document.getElementById('elapsed-time').textContent = `${m}m ${s}s elapsed`;
        }
    }

    // ── Charts ─────────────────────────────────────────────────────────────

    const chartColors = [
        '#58a6ff', '#f85149', '#3fb950', '#d29922', '#bc8cff',
        '#39d2c0', '#f97583', '#79c0ff', '#56d364', '#e3b341',
    ];
    let colorIdx = 0;

    function nextColor() {
        const c = chartColors[colorIdx % chartColors.length];
        colorIdx++;
        return c;
    }

    function getOrCreateChart(canvasId, xLabel, yLabel, logY) {
        const ctx = document.getElementById(canvasId).getContext('2d');

        const scaleOpts = {
            x: {
                title: { display: true, text: xLabel, color: '#8b949e' },
                ticks: { color: '#8b949e' },
                grid: { color: 'rgba(48,54,61,0.5)' },
            },
            y: {
                title: { display: true, text: yLabel, color: '#8b949e' },
                ticks: { color: '#8b949e' },
                grid: { color: 'rgba(48,54,61,0.5)' },
            },
        };

        if (logY) {
            scaleOpts.y.type = 'logarithmic';
        }

        return new Chart(ctx, {
            type: 'line',
            data: { datasets: [] },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 300 },
                plugins: {
                    legend: {
                        labels: { color: '#8b949e', boxWidth: 12, font: { size: 11 } },
                        position: 'top',
                    },
                },
                scales: scaleOpts,
                elements: {
                    point: { radius: 1.5 },
                    line: { borderWidth: 1.5 },
                },
            },
        });
    }

    function addIdVgTrace(data) {
        if (!ivChart) {
            ivChart = getOrCreateChart('iv-chart', 'Gate Voltage (V)', '|Drain Current| (A)', true);
        }

        const absId = data.id.map(v => Math.abs(v));
        ivChart.data.datasets.push({
            label: `(${data.row},${data.col}) Vd=${data.vd}V`,
            data: data.vg.map((v, i) => ({ x: v, y: absId[i] })),
            borderColor: nextColor(),
            fill: false,
        });
        ivChart.update();
    }

    function addRecoveryTrace(data, label) {
        if (!recoveryChart) {
            recoveryChart = getOrCreateChart('recovery-chart', 'Gate Voltage (V)', '|Drain Current| (A)', true);
        }

        const absId = data.id.map(v => Math.abs(v));
        recoveryChart.data.datasets.push({
            label: `(${data.row},${data.col}) ${label}`,
            data: data.vg.map((v, i) => ({ x: v, y: absId[i] })),
            borderColor: nextColor(),
            fill: false,
        });
        recoveryChart.update();
    }

    function addCVTrace(data) {
        if (!cvChart) {
            cvChart = getOrCreateChart('cv-chart', 'DC Bias (V)', 'Capacitance (F)', false);
        }

        cvChart.data.datasets.push({
            label: `(${data.row},${data.col})`,
            data: data.dc_bias.map((v, i) => ({ x: v, y: data.capacitance[i] })),
            borderColor: nextColor(),
            fill: false,
        });
        cvChart.update();
    }

    // ── Tabs ───────────────────────────────────────────────────────────────

    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            document.querySelectorAll('.chart-container').forEach(c => c.classList.add('hidden'));
            document.getElementById(btn.dataset.tab + '-container').classList.remove('hidden');
        });
    });

    // ── Log ────────────────────────────────────────────────────────────────

    function addLog(message, level) {
        const container = document.getElementById('log-container');
        const entry = document.createElement('div');
        entry.className = `log-entry ${level || 'info'}`;

        const now = new Date();
        const time = now.toLocaleTimeString('en-US', { hour12: false });

        entry.innerHTML = `<span class="log-time">${time}</span>${escapeHtml(message)}`;
        container.appendChild(entry);
        container.scrollTop = container.scrollHeight;

        // Keep log size manageable
        while (container.children.length > 500) {
            container.removeChild(container.firstChild);
        }
    }

    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    document.getElementById('btn-clear-log').addEventListener('click', () => {
        document.getElementById('log-container').innerHTML = '';
    });

    // ── Button Handlers ────────────────────────────────────────────────────

    function disableButtons() {
        document.getElementById('btn-start').disabled = true;
        document.getElementById('btn-demo').disabled = true;
    }

    function enableButtons() {
        document.getElementById('btn-start').disabled = false;
        document.getElementById('btn-demo').disabled = false;
    }

    document.getElementById('btn-start').addEventListener('click', () => {
        if (!confirm('Start test run with real hardware?')) return;
        disableButtons();
        resetDashboard();
        fetch('/api/start', { method: 'POST' })
            .then(r => r.json())
            .then(d => addLog('Test run started', 'phase'))
            .catch(e => { addLog(`Failed to start: ${e}`, 'error'); enableButtons(); });
    });

    document.getElementById('btn-demo').addEventListener('click', () => {
        disableButtons();
        resetDashboard();
        fetch('/api/demo', { method: 'POST' })
            .then(r => r.json())
            .then(d => addLog('Demo run started (simulated instruments)', 'phase'))
            .catch(e => { addLog(`Failed to start demo: ${e}`, 'error'); enableButtons(); });
    });

    function resetDashboard() {
        // Reset grid
        for (let r = 0; r < gridRows; r++) {
            for (let c = 0; c < gridCols; c++) {
                setCellStatus(r, c, 'untested');
            }
        }
        document.getElementById('grid-stats').textContent = '';
        document.getElementById('progress-bar').style.width = '0%';
        document.getElementById('progress-text').textContent = 'Starting...';
        document.getElementById('elapsed-time').textContent = '';

        // Reset flow
        document.querySelectorAll('.flow-step').forEach(s => {
            s.classList.remove('active', 'complete');
        });

        // Reset charts
        colorIdx = 0;
        if (ivChart) { ivChart.destroy(); ivChart = null; }
        if (recoveryChart) { recoveryChart.destroy(); recoveryChart = null; }
        if (cvChart) { cvChart.destroy(); cvChart = null; }
    }

    // ── Init ───────────────────────────────────────────────────────────────
    buildGrid();
    addLog('Dashboard loaded — ready', 'info');

})();
