/**
 * Ghost Landscapes — Alpine Climate Verification Toolkit
 * Interactive data journalism interface
 */

let DATA = null;
let currentLocation = 'mer_de_glace';

// ── Data Loading ──────────────────────────────────────────────
async function init() {
  try {
    const r = await fetch('data/summary.json');
    DATA = await r.json();
  } catch {
    DATA = null;
  }

  setupTabs();
  setupGhostSlider();
  setupScrollReveal();
  renderLocation(currentLocation);
  renderCoverage();
  animateHeroCounters();
}

// ── Location Tabs ─────────────────────────────────────────────
function setupTabs() {
  document.querySelectorAll('.loc-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.loc-tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      currentLocation = tab.dataset.location;
      renderLocation(currentLocation);
    });
  });
}

// ── Ghost Slider (drag-based, optimized) ──────────────────────
function setupGhostSlider() {
  const canvas = document.getElementById('ghost-canvas');
  if (!canvas) return;

  const current = document.getElementById('ghost-current');
  const divider = document.getElementById('ghost-divider');
  if (!current || !divider) return;

  // GPU-accelerate the clipped element
  current.style.willChange = 'clip-path';
  divider.style.willChange = 'left';

  let dragging = false;
  let cachedRect = null;
  let rafId = 0;
  let lastPct = 50;

  function applySlider() {
    current.style.clipPath = `inset(0 ${100 - lastPct}% 0 0)`;
    divider.style.left = lastPct + '%';
    rafId = 0;
  }

  function updateSlider(clientX) {
    if (!cachedRect) cachedRect = canvas.getBoundingClientRect();
    lastPct = Math.max(0, Math.min(100, ((clientX - cachedRect.left) / cachedRect.width) * 100));
    if (!rafId) rafId = requestAnimationFrame(applySlider);
  }

  function startDrag(clientX) {
    dragging = true;
    cachedRect = canvas.getBoundingClientRect();
    document.body.classList.add('slider-active');
    updateSlider(clientX);
  }

  function stopDrag() {
    dragging = false;
    cachedRect = null;
    document.body.classList.remove('slider-active');
  }

  canvas.addEventListener('mousedown', e => { e.preventDefault(); startDrag(e.clientX); });
  window.addEventListener('mousemove', e => { if (dragging) updateSlider(e.clientX); });
  window.addEventListener('mouseup', stopDrag);

  canvas.addEventListener('touchstart', e => { startDrag(e.touches[0].clientX); }, { passive: true });
  window.addEventListener('touchmove', e => { if (dragging) updateSlider(e.touches[0].clientX); }, { passive: true });
  window.addEventListener('touchend', stopDrag);
}

// ── Render Location ───────────────────────────────────────────
function renderLocation(locId) {
  const loc = DATA && DATA.locations ? DATA.locations.find(l => l.id === locId) : null;
  if (!loc) return;

  // Ghost images
  const baseline = document.getElementById('ghost-baseline');
  const current = document.getElementById('ghost-current');
  baseline.src = loc.ghost_baseline;
  current.src = loc.ghost_current;

  // Reset slider to center
  current.style.clipPath = 'inset(0 50% 0 0)';
  document.getElementById('ghost-divider').style.left = '50%';

  baseline.onerror = () => { baseline.style.opacity = '0'; };
  baseline.onload = () => { baseline.style.opacity = '1'; };

  // GEE Sentinel-2 before/after
  const geeBaseline = document.getElementById('gee-baseline');
  const geeCurrent = document.getElementById('gee-current');
  if (geeBaseline) {
    geeBaseline.src = `assets/gee_s2_${locId}_2016.png`;
    geeBaseline.onerror = () => { geeBaseline.src = ''; geeBaseline.alt = 'No 2016 data'; };
  }
  if (geeCurrent) {
    geeCurrent.src = `assets/gee_s2_${locId}_2024.png`;
    geeCurrent.onerror = () => { geeCurrent.src = ''; geeCurrent.alt = 'No 2024 data'; };
  }

  // NDSI change map
  const ndsiChange = document.getElementById('ndsi-change');
  if (ndsiChange) {
    ndsiChange.src = `assets/gee_ndsi_change_${locId}_2016_2024.png`;
    ndsiChange.onerror = () => { ndsiChange.alt = 'No NDSI change data for this location'; ndsiChange.style.opacity = '0.3'; };
    ndsiChange.onload = () => { ndsiChange.style.opacity = '1'; };
  }

  // Metrics
  const glacierPct = loc.glacier_area_change_pct;
  const glacierKm = loc.glacier_area_change_km2;
  document.getElementById('m-glacier').textContent =
    `${glacierPct > 0 ? '+' : ''}${glacierPct.toFixed(1)}%`;
  document.getElementById('m-glacier-sub').textContent =
    `${glacierKm > 0 ? '+' : ''}${glacierKm.toFixed(2)} km\u00B2 since ~2000`;

  const snowTrend = loc.snow_days_trend_per_decade;
  document.getElementById('m-snow').textContent =
    `${snowTrend > 0 ? '+' : ''}${snowTrend.toFixed(1)}`;
  document.getElementById('m-snow-sub').textContent =
    `R\u00B2 = ${loc.snow_days_r2.toFixed(3)}`;

  const tempTrend = loc.temp_trend_c_per_decade;
  document.getElementById('m-temp').textContent =
    `+${tempTrend.toFixed(2)}`;
  document.getElementById('m-temp-sub').textContent =
    `Warming trend (p < 0.05)`;

  // Charts
  document.getElementById('chart-glacier').src = `assets/${locId}_area_timeseries.png`;
  document.getElementById('chart-snow').src = `assets/${locId}_trend.png`;
  document.getElementById('chart-temp').src = `assets/${locId}_temp_trend.png`;
  document.getElementById('chart-ndsi').src = `assets/${locId}_threshold_sensitivity.png`;

  // Handle missing chart images gracefully
  document.querySelectorAll('.chart-img').forEach(img => {
    img.onerror = () => { img.style.display = 'none'; };
    img.onload = () => { img.style.display = 'block'; };
  });

  // Claims
  renderClaims(loc.claims);
}

// ── Coverage Banner ───────────────────────────────────────────
function renderCoverage() {
  const bar = document.getElementById('coverage-bar');
  if (!DATA || !bar) return;

  const cov = (DATA.testability_coverage * 100).toFixed(0);
  const red = (DATA.disinformation_reduction * 100).toFixed(0);

  bar.innerHTML = `
    <div class="coverage-stat">
      <span class="coverage-stat-value">${cov}%</span>
      <span class="coverage-stat-label">of climate claims testable<br>with Earth observation data</span>
    </div>
    <div class="coverage-divider"></div>
    <div class="coverage-stat">
      <span class="coverage-stat-value">${red}%</span>
      <span class="coverage-stat-label">of media reach carrying<br>directly refutable claims</span>
    </div>
    <div class="coverage-divider"></div>
    <div class="coverage-stat">
      <span class="coverage-stat-value">3</span>
      <span class="coverage-stat-label">independent evidence tracks<br>cross-validated</span>
    </div>
  `;
}

// ── Claims ────────────────────────────────────────────────────
function renderClaims(claims) {
  const container = document.getElementById('claims-list');
  if (!container) return;
  container.innerHTML = '';

  if (!claims || !claims.length) {
    container.innerHTML = '<div style="text-align:center;padding:2rem;color:var(--c-text-3);">No claim data available.</div>';
    return;
  }

  claims.forEach(claim => {
    const card = document.createElement('div');
    card.className = 'claim-card';

    const verdictClass = `verdict-${claim.verdict}`;
    const verdictText = claim.verdict.replace(/_/g, ' ');

    card.innerHTML = `
      <div class="claim-header">
        <span class="verdict-badge ${verdictClass}">${verdictText}</span>
        <span class="claim-text">\u201C${escapeHtml(claim.text)}\u201D</span>
        <span class="claim-toggle">\u25BC</span>
      </div>
      <div class="claim-details">
        <div class="claim-details-inner">
          <div class="claim-evidence">${escapeHtml(claim.evidence_summary)}</div>
          <div class="claim-meta">
            <span>Media reach: <strong>${claim.gdelt_article_count}</strong> articles</span>
            <span>Avg tone: <strong>${claim.gdelt_avg_tone > 0 ? '+' : ''}${claim.gdelt_avg_tone.toFixed(1)}</strong></span>
          </div>
        </div>
      </div>
    `;

    card.querySelector('.claim-header').addEventListener('click', () => {
      card.classList.toggle('expanded');
    });

    container.appendChild(card);
  });
}

// ── Hero Counter Animation ────────────────────────────────────
function animateHeroCounters() {
  if (!DATA) return;

  const covTarget = Math.round(DATA.testability_coverage * 100);
  animateCounter('hero-coverage', 0, covTarget, 1200);
}

function animateCounter(id, from, to, duration) {
  const el = document.getElementById(id);
  if (!el) return;

  const start = performance.now();
  function tick(now) {
    const elapsed = now - start;
    const progress = Math.min(elapsed / duration, 1);
    // Ease out cubic
    const eased = 1 - Math.pow(1 - progress, 3);
    el.textContent = Math.round(from + (to - from) * eased);
    if (progress < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

// ── Scroll Reveal ─────────────────────────────────────────────
function setupScrollReveal() {
  // Add sr class to sections
  document.querySelectorAll('.section').forEach(s => s.classList.add('sr'));

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        e.target.classList.add('visible');
      }
    });
  }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

  document.querySelectorAll('.sr').forEach(el => observer.observe(el));
}

// ── Utility ───────────────────────────────────────────────────
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// ── Init ──────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', init);
