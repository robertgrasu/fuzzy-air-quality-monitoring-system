
const socket = io();

let sensorChart = null;
let membershipCharts = {
    co2: null,
    tvoc: null,
    temp: null,
    humidity: null
};
let defuzzChart = null;
let isManualMode = false;
let manualValues = {
    co2: 1000,
    tvoc: 200,
    temp: 22.0,
    humidity: 50
};

const themeToggle = document.getElementById('theme-toggle');
const body = document.body;

function loadTheme() {
    const theme = localStorage.getItem('theme') || 'light';
    if (theme === 'dark') {
        body.classList.add('dark-mode');
        themeToggle.innerHTML = '<i class="bx bxs-moon"></i>';
    }
}

function toggleTheme() {
    body.classList.toggle('dark-mode');
    const isDark = body.classList.contains('dark-mode');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
    themeToggle.innerHTML = isDark ? '<i class="bx bxs-moon"></i>' : '<i class="bx bxs-sun"></i>';

    updateAllChartsTheme();
}

themeToggle.addEventListener('click', toggleTheme);
loadTheme();

// Chart initialization
function createSensorChart() {
    const ctx = document.getElementById('chart-2');
    if (!ctx) return;

    sensorChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: 'CO₂ (ppm)',
                    data: [],
                    borderColor: '#3B82F6',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    borderWidth: 2,
                    tension: 0.4,
                    fill: true
                },
                {
                    label: 'TVOC (ppb)',
                    data: [],
                    borderColor: '#10B981',
                    backgroundColor: 'rgba(16, 185, 129, 0.1)',
                    borderWidth: 2,
                    tension: 0.4,
                    fill: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true,
                    position: 'top',
                    labels: {
                        color: getComputedStyle(document.documentElement)
                            .getPropertyValue('--text-primary').trim(),
                        font: { size: 11, weight: '600' }
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: {
                        color: getComputedStyle(document.documentElement)
                            .getPropertyValue('--text-gray').trim(),
                        font: { size: 10 }
                    }
                },
                y: {
                    grid: {
                        color: getComputedStyle(document.documentElement)
                            .getPropertyValue('--border-color').trim()
                    },
                    ticks: {
                        color: getComputedStyle(document.documentElement)
                            .getPropertyValue('--text-gray').trim(),
                        font: { size: 10 }
                    }
                }
            }
        }
    });
}

function updateSensorChart(data) {
    if (!sensorChart) return;

    const timestamp = data.timestamp || new Date().toLocaleTimeString();
    const co2 = data.sgp30?.eco2 || 0;
    const tvoc = data.sgp30?.tvoc || 0;

    sensorChart.data.labels.push(timestamp);
    sensorChart.data.datasets[0].data.push(co2);
    sensorChart.data.datasets[1].data.push(tvoc);

    if (sensorChart.data.labels.length > 20) {
        sensorChart.data.labels.shift();
        sensorChart.data.datasets[0].data.shift();
        sensorChart.data.datasets[1].data.shift();
    }

    sensorChart.update('none');
}

// Membership function chart
function createMembershipChart(canvasId, title, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return null;

    const isDark = body.classList.contains('dark-mode');

    const datasets = Object.keys(data).filter(k => k !== 'universe' && k !== 'current_value').map((key) => {
        const colors = {
            low: '#10B981',
            medium: '#F59E0B',
            high: '#EF4444',
            cold: '#60A5FA',
            comfortable: '#10B981',
            hot: '#EF4444',
            dry: '#F59E0B',
            normal: '#10B981',
            humid: '#3B82F6'
        };

        const translations = {
            'low': 'Low',
            'medium': 'Medium',
            'high': 'High',
            'cold': 'Cold',
            'comfortable': 'Comfortable',
            'hot': 'Hot',
            'dry': 'Dry',
            'normal': 'Normal',
            'humid': 'Humid'
        };

        const chartData = data.universe.map((x, idx) => ({
            x: x,
            y: data[key][idx]
        }));

        return {
            label: translations[key] || (key.charAt(0).toUpperCase() + key.slice(1)),
            data: chartData,
            borderColor: colors[key] || '#60A5FA',
            backgroundColor: 'transparent',
            borderWidth: 2,
            pointRadius: 0,
            tension: 0.4
        };
    });

    // plugin for vertical line at current value
    const verticalLinePlugin = {
        id: 'verticalLine',
        afterDraw: (chart) => {
            if (data.current_value === undefined) return;

            const ctx = chart.ctx;
            const xAxis = chart.scales.x;
            const yAxis = chart.scales.y;

            const currentVal = data.current_value;
            const xPos = xAxis.getPixelForValue(currentVal);

            // color based on dominant membership function
            const colors = {
                low: '#10B981',
                medium: '#F59E0B',
                high: '#EF4444',
                cold: '#60A5FA',
                comfortable: '#10B981',
                hot: '#EF4444',
                dry: '#F59E0B',
                normal: '#10B981',
                humid: '#3B82F6'
            };

            // find closest index to current value
            let closestIndex = 0;
            let minDiff = Math.abs(data.universe[0] - currentVal);
            for (let i = 1; i < data.universe.length; i++) {
                const diff = Math.abs(data.universe[i] - currentVal);
                if (diff < minDiff) {
                    minDiff = diff;
                    closestIndex = i;
                }
            }

            // find function with highest membership at this index
            let maxMembership = -1;
            let maxKey = 'low';
            Object.keys(data).forEach(key => {
                if (key !== 'universe' && key !== 'current_value') {
                    const membershipValue = data[key][closestIndex];
                    if (membershipValue > maxMembership) {
                        maxMembership = membershipValue;
                        maxKey = key;
                    }
                }
            });

            const lineColor = colors[maxKey] || '#8B5CF6';

            // draw vertical dashed line
            ctx.save();
            ctx.beginPath();
            ctx.setLineDash([6, 3]);
            ctx.strokeStyle = lineColor;
            ctx.lineWidth = 2;
            ctx.moveTo(xPos, yAxis.top);
            ctx.lineTo(xPos, yAxis.bottom);
            ctx.stroke();

            // draw label with background
            let displayVal;
            if (currentVal >= 5 && currentVal <= 45) {
                // Temperature 
                displayVal = currentVal.toFixed(2);
            } else if (currentVal <= 100) {
                // Humidity 
                displayVal = Math.round(currentVal);
            } else {
                // CO2/TVOC
                displayVal = Math.round(currentVal);
            }
            const labelWidth = displayVal.toString().length * 6 + 8;

            ctx.fillStyle = lineColor;
            ctx.fillRect(xPos - labelWidth/2, yAxis.top - 18, labelWidth, 14);
            ctx.fillStyle = '#FFF';
            ctx.font = 'bold 9px sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(`${displayVal}`, xPos, yAxis.top - 8);

            ctx.restore();
        }
    };

    return new Chart(ctx, {
        type: 'line',
        data: {
            datasets: datasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            aspectRatio: 2.5,
            plugins: {
                legend: {
                    display: true,
                    position: 'top',
                    labels: {
                        color: isDark ? '#CBD5E1' : '#1E293B',
                        font: { size: 10, weight: '600' },
                        boxWidth: 12,
                        boxHeight: 12
                    }
                },
                tooltip: { enabled: true }
            },
            scales: {
                x: {
                    type: 'linear',
                    display: true,
                    grid: { display: false },
                    min: data.universe[0],
                    max: data.universe[data.universe.length - 1],
                    ticks: {
                        color: isDark ? '#94A3B8' : '#64748B',
                        font: { size: 9 },
                        maxTicksLimit: 6
                    }
                },
                y: {
                    display: true,
                    min: 0,
                    max: 1,
                    grid: {
                        color: isDark ? 'rgba(148, 163, 184, 0.1)' : 'rgba(148, 163, 184, 0.2)'
                    },
                    ticks: {
                        color: isDark ? '#94A3B8' : '#64748B',
                        font: { size: 9 },
                        stepSize: 0.5
                    }
                }
            }
        },
        plugins: [verticalLinePlugin]
    });
}

function updateMembershipCharts(fuzzyData) {
    const plots = fuzzyData.membership_plots;

    if (membershipCharts.co2) membershipCharts.co2.destroy();
    membershipCharts.co2 = createMembershipChart('membership-co2', 'CO₂', plots.co2);
    updateMembershipValues('co2', fuzzyData.membership_values.co2);

    if (membershipCharts.tvoc) membershipCharts.tvoc.destroy();
    membershipCharts.tvoc = createMembershipChart('membership-tvoc', 'TVOC', plots.tvoc);
    updateMembershipValues('tvoc', fuzzyData.membership_values.tvoc);

    if (membershipCharts.temp) membershipCharts.temp.destroy();
    membershipCharts.temp = createMembershipChart('membership-temp', 'Temp', plots.temp);
    updateMembershipValues('temp', fuzzyData.membership_values.temp);

    if (membershipCharts.humidity) membershipCharts.humidity.destroy();
    membershipCharts.humidity = createMembershipChart('membership-humidity', 'Humidity', plots.humidity);
    updateMembershipValues('humidity', fuzzyData.membership_values.humidity);
}

function updateMembershipValues(variable, values) {
    const container = document.getElementById(`membership-${variable}-values`);
    if (!container) return;

    const translations = {
        'low': 'Low',
        'medium': 'Medium',
        'high': 'High',
        'cold': 'Cold',
        'comfortable': 'Comfortable',
        'hot': 'Hot',
        'dry': 'Dry',
        'normal': 'Normal',
        'humid': 'Humid'
    };

    container.innerHTML = Object.entries(values)
        .map(([key, value]) => {
            const className = key.includes('comfortable') || key.includes('normal') ? 'low' : key;
            const label = translations[key] || key;
            return `<div class="membership-value ${className}">${label}: ${value.toFixed(2)}</div>`;
        })
        .join('');
}

// Defuzzification chart
function createDefuzzificationChart(data) {
    const ctx = document.getElementById('defuzzification-plot');
    if (!ctx) return;

    if (defuzzChart) defuzzChart.destroy();

    const isDark = body.classList.contains('dark-mode');

    // Plugin for vertical line at output value
    const defuzzVerticalLinePlugin = {
        id: 'defuzzVerticalLine',
        afterDraw: (chart) => {
            if (data.centroid === undefined) return;

            const ctx = chart.ctx;
            const xAxis = chart.scales.x;
            const yAxis = chart.scales.y;

            const currentVal = data.centroid;
            const xPos = xAxis.getPixelForValue(currentVal);

            // Color based on quality value (0-100)
            let lineColor;
            if (currentVal >= 80) {
                lineColor = '#059669';  // Excellent
            } else if (currentVal >= 60) {
                lineColor = '#3B82F6';  // Good
            } else if (currentVal >= 40) {
                lineColor = '#F59E0B';  // Moderate
            } else if (currentVal >= 20) {
                lineColor = '#EF4444';  // Poor
            } else {
                lineColor = '#DC2626';  // Very Poor
            }

            // Draw vertical dashed line
            ctx.save();
            ctx.beginPath();
            ctx.setLineDash([8, 4]);
            ctx.strokeStyle = lineColor;
            ctx.lineWidth = 3;
            ctx.moveTo(xPos, yAxis.top);
            ctx.lineTo(xPos, yAxis.bottom);
            ctx.stroke();

            // Draw label
            const displayVal = currentVal.toFixed(1);
            const labelWidth = displayVal.toString().length * 7 + 10;

            ctx.fillStyle = lineColor;
            ctx.fillRect(xPos - labelWidth/2, yAxis.top - 20, labelWidth, 16);
            ctx.fillStyle = '#FFF';
            ctx.font = 'bold 10px sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(displayVal, xPos, yAxis.top - 8);

            ctx.restore();
        }
    };

    defuzzChart = new Chart(ctx, {
        type: 'line',
        data: {
            datasets: [
                {
                    label: 'Very Poor',
                    data: data.universe.map((x, idx) => ({x: x, y: data.very_poor[idx]})),
                    borderColor: '#DC2626',
                    backgroundColor: 'rgba(220, 38, 38, 0.1)',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: true
                },
                {
                    label: 'Poor',
                    data: data.universe.map((x, idx) => ({x: x, y: data.poor[idx]})),
                    borderColor: '#EF4444',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: true
                },
                {
                    label: 'Moderate',
                    data: data.universe.map((x, idx) => ({x: x, y: data.moderate[idx]})),
                    borderColor: '#F59E0B',
                    backgroundColor: 'rgba(245, 158, 11, 0.1)',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: true
                },
                {
                    label: 'Good',
                    data: data.universe.map((x, idx) => ({x: x, y: data.good[idx]})),
                    borderColor: '#3B82F6',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: true
                },
                {
                    label: 'Excellent',
                    data: data.universe.map((x, idx) => ({x: x, y: data.excellent[idx]})),
                    borderColor: '#059669',
                    backgroundColor: 'rgba(5, 150, 105, 0.1)',
                    borderWidth: 2,
                    pointRadius: 0,
                    fill: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            aspectRatio: 4,
            plugins: {
                legend: {
                    display: true,
                    position: 'top',
                    labels: {
                        color: isDark ? '#CBD5E1' : '#1E293B',
                        font: { size: 10, weight: '600' },
                        boxWidth: 12,
                        boxHeight: 12
                    }
                }
            },
            scales: {
                x: {
                    type: 'linear',
                    display: true,
                    grid: { display: false },
                    min: data.universe[0],
                    max: data.universe[data.universe.length - 1],
                    ticks: {
                        color: isDark ? '#94A3B8' : '#64748B',
                        font: { size: 9 },
                        maxTicksLimit: 10
                    }
                },
                y: {
                    display: true,
                    min: 0,
                    max: 1,
                    grid: {
                        color: isDark ? 'rgba(148, 163, 184, 0.1)' : 'rgba(148, 163, 184, 0.2)'
                    },
                    ticks: {
                        color: isDark ? '#94A3B8' : '#64748B',
                        font: { size: 9 }
                    }
                }
            }
        },
        plugins: [defuzzVerticalLinePlugin]
    });
}

// Active rules display
function updateActiveRules(rules) {
    const container = document.getElementById('active-rules');
    if (!container) return;

    if (!rules || rules.length === 0) {
        container.innerHTML = '<div class="no-rules">No active rules</div>';
        return;
    }

    container.innerHTML = rules.map(rule => `
        <div class="rule-item">
            <div class="rule-header">
                <span class="rule-id">Rule #${rule.id}</span>
                <span class="rule-activation">α = ${rule.activation.toFixed(3)}</span>
            </div>
            <div class="rule-text">
                <span class="rule-antecedent">IF ${rule.antecedent}</span><br>
                <span class="rule-consequent">THEN ${rule.consequent}</span>
            </div>
            <div class="activation-bar">
                <div class="activation-fill" style="width: ${(rule.activation * 100).toFixed(1)}%"></div>
            </div>
        </div>
    `).join('');
}

// Update sensor data
function updateSensorData(data) {
    document.getElementById('co2-value').textContent = data.sgp30?.eco2 || '--';
    document.getElementById('tvoc-value').textContent = data.sgp30?.tvoc || '--';
    document.getElementById('temp-value').textContent = data.avg_temp?.toFixed(1) || '--';
    document.getElementById('humidity-value').textContent = data.aht20?.humidity?.toFixed(1) || '--';

    updateSensorChart(data);
}

// Update fuzzy data
async function updateFuzzyData() {
    try {
        const response = await fetch('/api/fuzzy/esp32_2');
        if (!response.ok) {
            console.error('Fuzzy API error:', response.status);
            return;
        }

        const fuzzyData = await response.json();

        // Update fuzzy output score and label
        document.getElementById('fuzzy-score').textContent = fuzzyData.output_value.toFixed(1);
        document.getElementById('fuzzy-label').textContent = fuzzyData.output_label;

        updateMembershipCharts(fuzzyData);
        updateActiveRules(fuzzyData.active_rules);
        createDefuzzificationChart(fuzzyData.defuzzification_plot);

        // Update defuzz value and progress bar
        document.getElementById('defuzz-value').textContent = fuzzyData.output_value.toFixed(2);
        const barFill = document.getElementById('defuzz-bar-fill');
        if (barFill) {
            const val = fuzzyData.output_value;
            barFill.style.width = `${Math.min(100, Math.max(0, val))}%`;
            if (val >= 80) barFill.style.background = '#059669';
            else if (val >= 60) barFill.style.background = '#3B82F6';
            else if (val >= 40) barFill.style.background = '#F59E0B';
            else if (val >= 20) barFill.style.background = '#EF4444';
            else barFill.style.background = '#DC2626';
        }

    } catch (error) {
        console.error('Error updating fuzzy data:', error);
    }
}

// Manual control
function initManualMode() {
    const modeAutoBtn = document.getElementById('mode-auto');
    const modeManualBtn = document.getElementById('mode-manual');
    const manualPanel = document.getElementById('manual-control-panel');

    const co2Slider = document.getElementById('manual-co2');
    const tvocSlider = document.getElementById('manual-tvoc');
    const tempSlider = document.getElementById('manual-temp');
    const humiditySlider = document.getElementById('manual-humidity');
    const co2MaxInput = document.getElementById('manual-co2-max');
    const tvocMaxInput = document.getElementById('manual-tvoc-max');

    const co2Display = document.getElementById('manual-co2-display');
    const tvocDisplay = document.getElementById('manual-tvoc-display');
    const tempDisplay = document.getElementById('manual-temp-display');
    const humidityDisplay = document.getElementById('manual-humidity-display');

    modeAutoBtn.addEventListener('click', () => {
        isManualMode = false;
        modeAutoBtn.classList.add('active');
        modeManualBtn.classList.remove('active');
        manualPanel.style.display = 'none';
    });

    modeManualBtn.addEventListener('click', () => {
        isManualMode = true;
        modeManualBtn.classList.add('active');
        modeAutoBtn.classList.remove('active');
        manualPanel.style.display = 'block';
        updateManualMode();
    });

    // CO2 max value change
    co2MaxInput.addEventListener('input', (e) => {
        const maxVal = parseInt(e.target.value);
        if (maxVal >= 1000 && maxVal <= 20000) {
            co2Slider.max = maxVal;

            // Clamp current value if exceeding new max
            if (manualValues.co2 > maxVal) {
                manualValues.co2 = maxVal;
                co2Slider.value = maxVal;
                co2Display.textContent = maxVal;
            }

            if (isManualMode) updateManualMode();
        }
    });

    // TVOC max value change
    tvocMaxInput.addEventListener('input', (e) => {
        const maxVal = parseInt(e.target.value);
        if (maxVal >= 500 && maxVal <= 5000) {
            tvocSlider.max = maxVal;

            if (manualValues.tvoc > maxVal) {
                manualValues.tvoc = maxVal;
                tvocSlider.value = maxVal;
                tvocDisplay.textContent = maxVal;
            }

            if (isManualMode) updateManualMode();
        }
    });

    // Slider event listeners
    co2Slider.addEventListener('input', (e) => {
        manualValues.co2 = parseInt(e.target.value);
        co2Display.textContent = manualValues.co2;
        if (isManualMode) updateManualMode();
    });

    tvocSlider.addEventListener('input', (e) => {
        manualValues.tvoc = parseInt(e.target.value);
        tvocDisplay.textContent = manualValues.tvoc;
        if (isManualMode) updateManualMode();
    });

    tempSlider.addEventListener('input', (e) => {
        manualValues.temp = parseFloat(e.target.value);
        tempDisplay.textContent = manualValues.temp.toFixed(1);
        if (isManualMode) updateManualMode();
    });

    humiditySlider.addEventListener('input', (e) => {
        manualValues.humidity = parseInt(e.target.value);
        humidityDisplay.textContent = manualValues.humidity;
        if (isManualMode) updateManualMode();
    });
}

async function updateManualMode() {
    // Update displayed values
    document.getElementById('co2-value').textContent = manualValues.co2;
    document.getElementById('tvoc-value').textContent = manualValues.tvoc;
    document.getElementById('temp-value').textContent = manualValues.temp.toFixed(1);
    document.getElementById('humidity-value').textContent = manualValues.humidity;

    // Call fuzzy API with manual values
    try {
        const response = await fetch(`/api/fuzzy/manual?co2=${manualValues.co2}&tvoc=${manualValues.tvoc}&temp=${manualValues.temp}&humidity=${manualValues.humidity}`);
        if (!response.ok) return;

        const fuzzyData = await response.json();

        // Update fuzzy output score and label
        document.getElementById('fuzzy-score').textContent = fuzzyData.output_value.toFixed(1);
        document.getElementById('fuzzy-label').textContent = fuzzyData.output_label;

        updateMembershipCharts(fuzzyData);
        updateActiveRules(fuzzyData.active_rules);
        createDefuzzificationChart(fuzzyData.defuzzification_plot);

        // Update defuzz value and progress bar
        document.getElementById('defuzz-value').textContent = fuzzyData.output_value.toFixed(2);
        const barFill = document.getElementById('defuzz-bar-fill');
        if (barFill) {
            const val = fuzzyData.output_value;
            barFill.style.width = `${Math.min(100, Math.max(0, val))}%`;
            if (val >= 80) barFill.style.background = '#059669';
            else if (val >= 60) barFill.style.background = '#3B82F6';
            else if (val >= 40) barFill.style.background = '#F59E0B';
            else if (val >= 20) barFill.style.background = '#EF4444';
            else barFill.style.background = '#DC2626';
        }

    } catch (error) {
        console.error('Error updating manual fuzzy data:', error);
    }
}

// WebSocket Events
socket.on('mqtt_data', function(msg) {
    if (msg.device === 'esp32_2' && !isManualMode) {
        updateSensorData(msg.data);
        setTimeout(updateFuzzyData, 500);
        setTimeout(updateANFISPrediction, 1000);
    }
});

socket.on('connect', function() {
    console.log('Connected to WebSocket');
});

socket.on('disconnect', function() {
    console.log('Disconnected from WebSocket');
});

function updateAllChartsTheme() {
    if (sensorChart) {
        const oldData = {
            labels: sensorChart.data.labels,
            co2: sensorChart.data.datasets[0].data,
            tvoc: sensorChart.data.datasets[1].data
        };
        sensorChart.destroy();
        createSensorChart();
        sensorChart.data.labels = oldData.labels;
        sensorChart.data.datasets[0].data = oldData.co2;
        sensorChart.data.datasets[1].data = oldData.tvoc;
        sensorChart.update();
    }

    updateFuzzyData();
}

async function updateANFISStatus() {
    try {
        const response = await fetch('/api/anfis/status');
        const status = await response.json();

        if (status.ready && status.trained) {
            document.getElementById('anfis-banner').style.display = 'block';
            document.getElementById('anfis-status-badge').textContent = 'Active';
            document.getElementById('anfis-samples').textContent = `${status.total_measurements} measurements`;

            if (status.last_training) {
                const el = document.getElementById('anfis-last-train');
                if (el) {
                    const date = new Date(status.last_training);
                    el.textContent = `Trained: ${date.toLocaleDateString()} ${date.toLocaleTimeString()}`;
                }
            }
        } else {
            document.getElementById('anfis-banner').style.display = 'none';
        }
    } catch (error) {
        console.error('Error checking ANFIS status:', error);
    }
}

async function updateANFISPrediction() {
    try {
        const response = await fetch('/api/anfis/predict-future?minutes=5&lookback=20');
        if (!response.ok) return;

        const anfis = await response.json();

        if (anfis.prediction !== null && anfis.prediction !== undefined) {
            document.getElementById('anfis-score').textContent = anfis.prediction.toFixed(1);
            document.getElementById('anfis-label').textContent = anfis.label;
        }
    } catch (error) {
        console.error('Error updating ANFIS prediction:', error);
    }
}

async function init() {
    createSensorChart();
    initManualMode();

    updateANFISStatus();
    setInterval(updateANFISStatus, 60000);

    try {
        const response = await fetch('/api/current');
        const data = await response.json();

        if (data.esp32_2) {
            updateSensorData(data.esp32_2);
            setTimeout(updateFuzzyData, 1000);
            setTimeout(updateANFISPrediction, 1500);
        }
    } catch (error) {
        console.error('Error loading initial data:', error);
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}
