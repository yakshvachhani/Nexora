/**
 * Chart.js builders and lifecycle registry for Member 3.
 * Every created chart is tracked so unmount() destroys all instances cleanly.
 */

const PALETTE = {
  primaryDark: "#103D36",
  primary: "#13765E",
  accent: "#BFF580",
  soft: "#E4F2EA",
  text: "#152F2D",
  muted: "#526762",
  border: "#DFE8E2",
  pos: "#15803D",
  neg: "#DC2626",
  warn: "#D97706",
  info: "#2563EB",
  slate: "#64748B",
  purple: "#7C3AED",
};

const COMPARE_COLORS = [PALETTE.primary, PALETTE.info, PALETTE.warn, PALETTE.purple];

export function createChartRegistry() {
  const instances = new Map();

  function destroy(key) {
    if (instances.has(key)) {
      try { instances.get(key).destroy(); } catch (_e) { /* noop */ }
      instances.delete(key);
    }
  }

  function destroyAll() {
    for (const chart of instances.values()) {
      try { chart.destroy(); } catch (_e) { /* noop */ }
    }
    instances.clear();
  }

  function register(key, chart) {
    destroy(key);
    instances.set(key, chart);
    return chart;
  }

  return { destroy, destroyAll, register, get: (k) => instances.get(k) };
}

function baseFont() {
  return { family: "'Inter', system-ui, -apple-system, sans-serif", size: 11 };
}

export function renderPriceChart(registry, key, canvas, payload, opts = {}) {
  if (!canvas || typeof window.Chart === "undefined") return null;
  const ctx = canvas.getContext("2d");
  const {
    bars = [],
    indicators = {},
    chartType = "area", // area | line | candle
    showSma = false,
    showEma = false,
    showBb = false,
    comparison = null,
    markers = [],
    onMarkerClick = null,
  } = payload;

  // Normalized multi-series comparison mode
  if (comparison && comparison.dates && comparison.dates.length > 0 && comparison.series) {
    const syms = Object.keys(comparison.series);
    const datasets = syms.map((sym, i) => ({
      label: `${sym} (Rebased = 100)`,
      data: comparison.series[sym],
      borderColor: COMPARE_COLORS[i % COMPARE_COLORS.length],
      backgroundColor: "transparent",
      borderWidth: 2,
      pointRadius: 0,
      pointHoverRadius: 4,
      tension: 0.15,
      spanGaps: true,
    }));
    const chart = new window.Chart(ctx, {
      type: "line",
      data: { labels: comparison.dates, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: true, position: "top", labels: { font: baseFont(), color: PALETTE.text } },
          tooltip: {
            callbacks: {
              label: (item) => `${item.dataset.label}: ${item.parsed.y != null ? item.parsed.y.toFixed(2) : "N/A"}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: PALETTE.muted, font: baseFont(), maxTicksLimit: 8 } },
          y: { grid: { color: "#EEF3EF" }, ticks: { color: PALETTE.muted, font: baseFont() } },
        },
      },
    });
    return registry.register(key, chart);
  }

  const labels = bars.map((b) => b.date);
  const closes = bars.map((b) => b.close);
  const datasets = [];

  // Event marker plugin for Detective Timeline
  const markerDates = new Map();
  for (const m of markers) {
    markerDates.set(m.date, m);
  }
  const eventLinePlugin = {
    id: "smMarketEventMarkers",
    afterDatasetsDraw(chart) {
      if (!markers.length) return;
      const { ctx: c, chartArea, scales } = chart;
      if (!chartArea || !scales.x) return;
      markers.forEach((m) => {
        const idx = labels.indexOf(m.date);
        if (idx === -1) return;
        const x = scales.x.getPixelForValue(idx);
        c.save();
        c.beginPath();
        c.setLineDash([4, 3]);
        c.strokeStyle = m.type === "event" ? PALETTE.warn : PALETTE.info;
        c.lineWidth = 1.5;
        c.moveTo(x, chartArea.top);
        c.lineTo(x, chartArea.bottom);
        c.stroke();
        c.setLineDash([]);
        c.fillStyle = m.type === "event" ? PALETTE.warn : PALETTE.info;
        c.beginPath();
        c.arc(x, chartArea.top + 8, 5, 0, Math.PI * 2);
        c.fill();
        c.restore();
      });
    },
  };

  if (chartType === "candle") {
    // High-low wick plugin drawn under floating body bars (works natively in Chart.js v4)
    const wickPlugin = {
      id: "smMarketWicks",
      beforeDatasetsDraw(chart) {
        const { ctx: c, scales } = chart;
        const meta = chart.getDatasetMeta(0);
        if (!meta || !meta.data) return;
        c.save();
        bars.forEach((b, i) => {
          const el = meta.data[i];
          if (!el || b.high == null || b.low == null) return;
          const up = (b.close ?? 0) >= (b.open ?? b.close ?? 0);
          c.strokeStyle = up ? PALETTE.pos : PALETTE.neg;
          c.lineWidth = 1.3;
          c.beginPath();
          c.moveTo(el.x, scales.y.getPixelForValue(b.high));
          c.lineTo(el.x, scales.y.getPixelForValue(b.low));
          c.stroke();
        });
        c.restore();
      },
    };
    datasets.push({
      label: `${opts.symbol || "Price"} OHLC`,
      type: "bar",
      data: bars.map((b) => [Math.min(b.open ?? b.close, b.close), Math.max(b.open ?? b.close, b.close)]),
      backgroundColor: bars.map((b) => ((b.close ?? 0) >= (b.open ?? b.close ?? 0) ? PALETTE.pos : PALETTE.neg)),
      borderColor: bars.map((b) => ((b.close ?? 0) >= (b.open ?? b.close ?? 0) ? PALETTE.pos : PALETTE.neg)),
      borderWidth: 1,
      minBarLength: 2,
      barPercentage: 0.7,
    });
    const overlays = _indicatorOverlays({ showSma, showEma, showBb, indicators });
    datasets.push(...overlays);

    const chart = new window.Chart(ctx, {
      type: "bar",
      data: { labels, datasets },
      plugins: [wickPlugin, eventLinePlugin],
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: datasets.length > 1, position: "top", labels: { font: baseFont(), color: PALETTE.text } },
          tooltip: {
            callbacks: {
              label: (item) => {
                if (item.datasetIndex === 0) {
                  const b = bars[item.dataIndex];
                  return `O: ${b.open ?? "—"}  H: ${b.high ?? "—"}  L: ${b.low ?? "—"}  C: ${b.close ?? "—"}`;
                }
                return `${item.dataset.label}: ${item.parsed.y != null ? item.parsed.y.toFixed(2) : "N/A"}`;
              },
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: PALETTE.muted, font: baseFont(), maxTicksLimit: 8 } },
          y: { grid: { color: "#EEF3EF" }, ticks: { color: PALETTE.muted, font: baseFont() } },
        },
      },
    });
    return registry.register(key, chart);
  }

  const positive = closes.length >= 2 ? closes[closes.length - 1] >= closes[0] : true;
  const stroke = opts.color || (positive ? PALETTE.primary : PALETTE.neg);
  let fillColor = "transparent";
  if (chartType === "area") {
    const grad = ctx.createLinearGradient(0, 0, 0, canvas.height || 260);
    grad.addColorStop(0, positive ? "rgba(19, 118, 94, 0.18)" : "rgba(220, 38, 38, 0.16)");
    grad.addColorStop(1, "rgba(255, 255, 255, 0.0)");
    fillColor = grad;
  }

  datasets.push({
    label: opts.symbol || "Close",
    data: closes,
    borderColor: stroke,
    backgroundColor: fillColor,
    fill: chartType === "area",
    borderWidth: 2,
    pointRadius: bars.map((b) => (markerDates.has(b.date) ? 5 : 0)),
    pointBackgroundColor: bars.map((b) => {
      const m = markerDates.get(b.date);
      if (!m) return stroke;
      return m.type === "event" ? PALETTE.warn : PALETTE.info;
    }),
    pointBorderColor: "#FFFFFF",
    pointBorderWidth: 1.5,
    pointHoverRadius: 5,
    tension: 0.18,
  });

  datasets.push(..._indicatorOverlays({ showSma, showEma, showBb, indicators }));

  const chart = new window.Chart(ctx, {
    type: "line",
    data: { labels, datasets },
    plugins: [eventLinePlugin],
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      onClick: (_evt, elements) => {
        if (onMarkerClick && elements.length > 0) {
          const idx = elements[0].index;
          const dt = labels[idx];
          if (markerDates.has(dt)) onMarkerClick(markerDates.get(dt));
        }
      },
      plugins: {
        legend: { display: datasets.length > 1, position: "top", labels: { font: baseFont(), color: PALETTE.text } },
        tooltip: {
          callbacks: {
            afterBody: (items) => {
              const dt = labels[items[0]?.dataIndex];
              const m = markerDates.get(dt);
              return m ? [`\n• Marker: ${m.title}`] : [];
            },
          },
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: PALETTE.muted, font: baseFont(), maxTicksLimit: 8 } },
        y: { grid: { color: "#EEF3EF" }, ticks: { color: PALETTE.muted, font: baseFont() } },
      },
    },
  });
  return registry.register(key, chart);
}

function _indicatorOverlays({ showSma, showEma, showBb, indicators }) {
  const ds = [];
  if (showSma && indicators.sma_20) {
    ds.push({ label: "SMA 20", type: "line", data: indicators.sma_20, borderColor: PALETTE.info, borderWidth: 1.4, pointRadius: 0, fill: false, spanGaps: false });
  }
  if (showSma && indicators.sma_50) {
    ds.push({ label: "SMA 50", type: "line", data: indicators.sma_50, borderColor: PALETTE.warn, borderWidth: 1.4, pointRadius: 0, fill: false, spanGaps: false });
  }
  if (showSma && indicators.sma_200) {
    ds.push({ label: "SMA 200", type: "line", data: indicators.sma_200, borderColor: PALETTE.purple, borderWidth: 1.4, pointRadius: 0, fill: false, spanGaps: false });
  }
  if (showEma && indicators.ema_20) {
    ds.push({ label: "EMA 20", type: "line", data: indicators.ema_20, borderColor: "#0EA5E9", borderDash: [4, 3], borderWidth: 1.4, pointRadius: 0, fill: false, spanGaps: false });
  }
  if (showBb && indicators.bollinger) {
    ds.push({ label: "BB Upper", type: "line", data: indicators.bollinger.upper, borderColor: "rgba(100,116,139,0.65)", borderDash: [3, 3], borderWidth: 1, pointRadius: 0, fill: false });
    ds.push({ label: "BB Lower", type: "line", data: indicators.bollinger.lower, borderColor: "rgba(100,116,139,0.65)", borderDash: [3, 3], borderWidth: 1, pointRadius: 0, fill: "-1", backgroundColor: "rgba(100,116,139,0.06)" });
  }
  return ds;
}

export function renderVolumeChart(registry, key, canvas, bars = []) {
  if (!canvas || typeof window.Chart === "undefined") return null;
  const chart = new window.Chart(canvas.getContext("2d"), {
    type: "bar",
    data: {
      labels: bars.map((b) => b.date),
      datasets: [{
        label: "Volume",
        data: bars.map((b) => b.volume ?? 0),
        backgroundColor: bars.map((b) => ((b.close ?? 0) >= (b.open ?? b.close ?? 0) ? "rgba(21,128,61,0.45)" : "rgba(220,38,38,0.42)")),
        borderRadius: 2,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { display: false },
        y: { grid: { color: "#F1F5F2" }, ticks: { color: PALETTE.muted, font: { size: 10 }, maxTicksLimit: 3 } },
      },
    },
  });
  return registry.register(key, chart);
}

export function renderRsiChart(registry, key, canvas, dates = [], rsiVals = []) {
  if (!canvas || typeof window.Chart === "undefined") return null;
  const chart = new window.Chart(canvas.getContext("2d"), {
    type: "line",
    data: {
      labels: dates,
      datasets: [
        { label: "RSI (14)", data: rsiVals, borderColor: PALETTE.purple, borderWidth: 1.8, pointRadius: 0, tension: 0.15 },
        { label: "70", data: dates.map(() => 70), borderColor: "rgba(220,38,38,0.4)", borderDash: [4, 4], borderWidth: 1, pointRadius: 0 },
        { label: "30", data: dates.map(() => 30), borderColor: "rgba(21,128,61,0.4)", borderDash: [4, 4], borderWidth: 1, pointRadius: 0 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { display: false },
        y: { min: 0, max: 100, ticks: { stepSize: 30, font: { size: 10 }, color: PALETTE.muted }, grid: { color: "#F1F5F2" } },
      },
    },
  });
  return registry.register(key, chart);
}

export function renderMacdChart(registry, key, canvas, dates = [], macdObj = {}) {
  if (!canvas || typeof window.Chart === "undefined") return null;
  const chart = new window.Chart(canvas.getContext("2d"), {
    data: {
      labels: dates,
      datasets: [
        {
          type: "bar", label: "Histogram", data: macdObj.histogram || [],
          backgroundColor: (macdObj.histogram || []).map((v) => ((v ?? 0) >= 0 ? "rgba(21,128,61,0.45)" : "rgba(220,38,38,0.45)")),
        },
        { type: "line", label: "MACD", data: macdObj.macd || [], borderColor: PALETTE.info, borderWidth: 1.6, pointRadius: 0 },
        { type: "line", label: "Signal", data: macdObj.signal || [], borderColor: PALETTE.warn, borderWidth: 1.4, pointRadius: 0 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: true, labels: { boxWidth: 10, font: { size: 10 } } } },
      scales: {
        x: { display: false },
        y: { ticks: { font: { size: 10 }, color: PALETTE.muted }, grid: { color: "#F1F5F2" } },
      },
    },
  });
  return registry.register(key, chart);
}

export function renderBarFinancialsChart(registry, key, canvas, rows = [], labelKey = "period_label") {
  if (!canvas || typeof window.Chart === "undefined") return null;
  const chart = new window.Chart(canvas.getContext("2d"), {
    type: "bar",
    data: {
      labels: rows.map((r) => r[labelKey]),
      datasets: [
        { label: "Revenue (₹ Cr)", data: rows.map((r) => r.line_items?.revenue ?? null), backgroundColor: PALETTE.primary, borderRadius: 6 },
        { label: "Net Profit (₹ Cr)", data: rows.map((r) => r.line_items?.net_profit ?? null), backgroundColor: PALETTE.accent, borderRadius: 6 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "top", labels: { font: baseFont(), color: PALETTE.text } } },
      scales: {
        x: { grid: { display: false }, ticks: { color: PALETTE.muted, font: baseFont() } },
        y: { grid: { color: "#EEF3EF" }, ticks: { color: PALETTE.muted, font: baseFont() } },
      },
    },
  });
  return registry.register(key, chart);
}

export function renderDonutChart(registry, key, canvas, labels = [], values = [], colors = null) {
  if (!canvas || typeof window.Chart === "undefined") return null;
  const defaultColors = [PALETTE.primaryDark, PALETTE.primary, "#2EA07F", PALETTE.info, PALETTE.warn, PALETTE.purple, "#94A3B8", PALETTE.accent];
  const chart = new window.Chart(canvas.getContext("2d"), {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: colors || defaultColors.slice(0, labels.length),
        borderWidth: 2,
        borderColor: "#FFFFFF",
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: {
        legend: { position: "right", labels: { font: baseFont(), color: PALETTE.text, boxWidth: 12 } },
      },
    },
  });
  return registry.register(key, chart);
}
