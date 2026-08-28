// 公共工具
function applyThemeVars(theme) {
  if (!theme) return;
  const root = document.documentElement;
  const map = {
    bg_primary: '--bg-primary',
    bg_secondary: '--bg-secondary',
    accent: '--accent',
    accent2: '--accent2',
    text: '--text',
    text_muted: '--text-muted',
    card_bg: '--card-bg',
    border: '--border',
    font_family: '--font',
  };
  Object.keys(map).forEach(k => {
    if (theme[k]) root.style.setProperty(map[k], theme[k]);
  });
}

function chartColors() {
  const t = window.APP_THEME || {};
  return {
    text: t.text || '#e8eef7',
    muted: t.text_muted || '#8fa3bf',
    accent: t.accent || '#c9a227',
    accent2: t.accent2 || '#3d8bfd',
    bg: t.bg_secondary || '#12253f',
    palette: ['#c9a227', '#3d8bfd', '#3ecf8e', '#e85d5d', '#a78bfa', '#38bdf8', '#f472b6', '#fb923c'],
  };
}

function baseChartOption() {
  const c = chartColors();
  return {
    backgroundColor: 'transparent',
    textStyle: { color: c.text, fontFamily: 'Noto Sans SC' },
    legend: { textStyle: { color: c.muted } },
    grid: { left: 45, right: 20, top: 40, bottom: 30 },
    tooltip: { trigger: 'axis', backgroundColor: 'rgba(10,22,40,0.92)', borderColor: c.accent },
  };
}

function congColor(v) {
  if (v >= 70) return '#e85d5d';
  if (v >= 40) return '#f0c040';
  return '#3ecf8e';
}

function tickClock() {
  const el = document.getElementById('clock');
  if (!el) return;
  const d = new Date();
  el.textContent = d.toLocaleString('zh-CN');
}
setInterval(tickClock, 1000);
tickClock();

async function fetchJSON(url, opts) {
  const res = await fetch(url, opts);
  return res.json();
}

window.HV = { applyThemeVars, chartColors, baseChartOption, congColor, fetchJSON };