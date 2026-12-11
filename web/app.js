/* LaunchLens — Editorial Data-Journalism Studio Controller */
"use strict";

(function () {
  const CARD_LABELS = {
    launchpad_survival: "Solana Launchpad Liquidity Survival",
    treasury_risk: "Public SOL Treasury Cost-Basis Risk",
    narrative_pulse: "Solana Sector Velocity & Narrative Pulse",
  };

  const state = {
    activeView: "survival",
    study: null,
    treasury: null,
    brief: null,
    liveSolUsd: null,
    solPriceOverride: null,
    activeScenario: "spot",

    // View 1 filters
    poolLaunchpadFilter: "all",
    poolDumpOnly: false,
    poolSearch: "",

    // View 2 filters
    treasuryStatusFilter: "all",
    treasurySearch: "",
    selectedCompanyName: null,

    // View 3 publishing state
    activeCardId: "launchpad_survival",
    previewMode: "iframe",
    snippetMode: "iframe",
    publishMode: "thread",

    // Async control
    stressTimer: null,
    stressSeq: 0,
    toastSeq: 0,
  };

  // ==================== DOM HELPERS ====================
  function $(id) {
    return document.getElementById(id);
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // ==================== FORMATTERS ====================
  function fmtUsdCompact(value) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    const num = Number(value);
    const abs = Math.abs(num);
    const sign = num < 0 ? "-" : "";
    if (abs >= 1e9) return sign + "$" + (abs / 1e9).toFixed(2) + "B";
    if (abs >= 1e6) return sign + "$" + (abs / 1e6).toFixed(2) + "M";
    if (abs >= 1e3) return sign + "$" + (abs / 1e3).toFixed(1) + "K";
    return sign + "$" + abs.toFixed(0);
  }

  function fmtUsdSignedCompact(value) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    const num = Number(value);
    const prefix = num > 0 ? "+" : "";
    return prefix + fmtUsdCompact(num);
  }

  function fmtPrice(value) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    return "$" + Number(value).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  function fmtInt(value) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    return Math.round(Number(value)).toLocaleString("en-US");
  }

  function fmtSolCompact(value) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    const num = Number(value);
    if (Math.abs(num) >= 1e6) return (num / 1e6).toFixed(2) + "M SOL";
    if (Math.abs(num) >= 1e3) return (num / 1e3).toFixed(1) + "K SOL";
    return Math.round(num).toLocaleString("en-US") + " SOL";
  }

  function fmtPct(value, digits) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    const d = digits == null ? 1 : digits;
    return Number(value).toFixed(d) + "%";
  }

  function fmtSignedPct(value, digits) {
    if (value == null || Number.isNaN(Number(value))) return "--";
    const d = digits == null ? 1 : digits;
    const num = Number(value);
    const prefix = num > 0 ? "+" : "";
    return prefix + num.toFixed(d) + "%";
  }

  function fmtAge(hours) {
    if (hours == null || Number.isNaN(Number(hours))) return "\u2014";
    const h = Number(hours);
    if (h < 1) return Math.max(1, Math.round(h * 60)) + "m";
    if (h < 48) return h.toFixed(1) + "h";
    return (h / 24).toFixed(1) + "d";
  }

  function fmtUtcShort(iso) {
    if (!iso) return "--";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return String(iso);
    const yyyy = d.getUTCFullYear();
    const mm = String(d.getUTCMonth() + 1).padStart(2, "0");
    const dd = String(d.getUTCDate()).padStart(2, "0");
    const hh = String(d.getUTCHours()).padStart(2, "0");
    const mi = String(d.getUTCMinutes()).padStart(2, "0");
    return yyyy + "-" + mm + "-" + dd + " " + hh + ":" + mi + " UTC";
  }

  function formatApiTier(rawTier) {
    const tierStr =
      typeof rawTier === "string"
        ? rawTier
        : rawTier && typeof rawTier === "object"
          ? String(rawTier.tier || rawTier.label || "public_zero_key")
          : "public_zero_key";
    const normalized = tierStr.toLowerCase();
    if (normalized.indexOf("pro") !== -1) return "CoinGecko Pro";
    if (normalized.indexOf("demo") !== -1) return "CoinGecko Demo";
    return "Public Zero-Key";
  }

  function shortenAddress(addr) {
    if (!addr) return "";
    const text = String(addr);
    if (text.length <= 12) return text;
    return text.slice(0, 4) + "..." + text.slice(-4);
  }

  function truncateText(text, maxChars) {
    const s = String(text || "");
    if (s.length <= maxChars) return s;
    return s.slice(0, Math.max(1, maxChars - 3)).trimEnd() + "...";
  }

  // ==================== TOAST & CLIPBOARD ====================
  function showToast(message) {
    const region = $("toast-region");
    if (!region) return;
    const item = document.createElement("div");
    item.className = "toast-item";
    item.textContent = message;
    region.appendChild(item);

    while (region.children.length > 3) {
      region.removeChild(region.firstChild);
    }

    window.setTimeout(function () {
      if (item.parentNode === region) {
        region.removeChild(item);
      }
    }, 2600);
  }

  async function copyText(text, successMessage) {
    if (!text) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      showToast(successMessage || "Copied to clipboard");
    } catch (_err) {
      showToast("Clipboard copy blocked by browser policy");
    }
  }

  // ==================== THEME TOGGLE ====================
  function syncThemeButton() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    const label = $("theme-toggle-label");
    if (label) {
      label.textContent = current === "dark" ? "Light" : "Dark";
    }
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("launchlens_theme", next);
    } catch (_err) {
      // Ignore storage failures in private browsing.
    }
    syncThemeButton();
  }

  // ==================== VIEW SWITCHING ====================
  function switchView(viewId) {
    state.activeView = viewId;
    const tabs = document.querySelectorAll(".section-tab[data-view]");
    tabs.forEach(function (btn) {
      const isMatch = btn.getAttribute("data-view") === viewId;
      btn.classList.toggle("is-active", isMatch);
      btn.setAttribute("aria-selected", isMatch ? "true" : "false");
    });

    const panels = {
      survival: $("view-survival"),
      treasury: $("view-treasury"),
      embeds: $("view-embeds"),
    };
    Object.keys(panels).forEach(function (key) {
      const el = panels[key];
      if (el) {
        el.classList.toggle("is-active", key === viewId);
      }
    });

    if (viewId === "embeds") {
      syncEmbedPreview();
    }
  }

  // ==================== API LOADING ====================
  function showErrorBanner(msg) {
    const banner = $("error-banner");
    const textEl = $("error-banner-text");
    if (textEl) textEl.textContent = msg;
    if (banner) banner.classList.remove("is-hidden");
  }

  function hideErrorBanner() {
    const banner = $("error-banner");
    if (banner) banner.classList.add("is-hidden");
  }

  async function fetchJson(url) {
    const res = await fetch(url, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
    if (!res.ok) {
      throw new Error("HTTP " + res.status + " from " + url);
    }
    return res.json();
  }

  async function loadAllData(showRefreshToast) {
    try {
      hideErrorBanner();
      const query =
        state.solPriceOverride != null
          ? "?sol_price_override=" + encodeURIComponent(state.solPriceOverride.toFixed(2))
          : "";

      const results = await Promise.all([
        fetchJson("/api/study"),
        fetchJson("/api/treasury" + query),
        fetchJson("/api/brief" + query),
      ]);

      state.study = results[0];
      state.treasury = results[1];
      state.brief = results[2];

      if (state.treasury && state.treasury.live_sol_usd) {
        state.liveSolUsd = Number(state.treasury.live_sol_usd);
      } else if (state.study && state.study.sol_usd) {
        state.liveSolUsd = Number(state.study.sol_usd);
      }

      syncSliderToCurrentPrice();
      renderMastheadAndColophon();
      renderSurvivalView();
      renderTreasuryView();
      renderEmbedsAndBriefView();

      if (showRefreshToast) {
        showToast("Live Solana study & treasury data refreshed");
      }
    } catch (err) {
      showErrorBanner("Unable to load live LaunchLens analytics (" + (err && err.message ? err.message : "network error") + ").");
    }
  }

  async function fetchStressScenario(overridePrice) {
    const seq = ++state.stressSeq;
    const query =
      overridePrice != null
        ? "?sol_price_override=" + encodeURIComponent(Number(overridePrice).toFixed(2))
        : "";
    try {
      const results = await Promise.all([
        fetchJson("/api/treasury" + query),
        fetchJson("/api/brief" + query),
      ]);
      if (seq !== state.stressSeq) return;
      state.treasury = results[0];
      state.brief = results[1];
      hideErrorBanner();
      renderTreasuryView();
      renderEmbedsAndBriefView();
    } catch (err) {
      if (seq !== state.stressSeq) return;
      showErrorBanner("Stress-test API call failed (" + (err && err.message ? err.message : "error") + ").");
    }
  }

  // ==================== MASTHEAD & COLOPHON ====================
  function renderMastheadAndColophon() {
    const study = state.study;
    if (!study) return;

    const solSpot = state.liveSolUsd != null ? state.liveSolUsd : study.sol_usd;
    const solEl = $("masthead-sol-spot");
    if (solEl) solEl.textContent = fmtPrice(solSpot);

    const slotEl = $("masthead-slot");
    if (slotEl) {
      slotEl.textContent = study.solana_slot ? "#" + fmtInt(study.solana_slot) : "--";
    }

    const tierEl = $("colophon-tier");
    if (tierEl) tierEl.textContent = "API: " + formatApiTier(study.api_tier);

    const capEl = $("colophon-captured");
    if (capEl) capEl.textContent = "Captured: " + fmtUtcShort(study.captured_at_utc);
  }

  // ==================== VIEW 1: LAUNCHPAD SURVIVAL ====================
  function renderSurvivalView() {
    const study = state.study;
    if (!study) return;

    const hm = study.headline_metrics || {};
    const launchpads = Array.isArray(study.launchpads) ? study.launchpads : [];

    // Dynamic editorial front-page insight headline
    const byId = {};
    launchpads.forEach(function (lp) {
      byId[lp.id] = lp;
    });

    const gradLp =
      byId["pumpswap"] ||
      (launchpads.length
        ? launchpads.slice().sort(function (a, b) {
            return b.survival_10k_pct - a.survival_10k_pct || b.median_reserve_usd - a.median_reserve_usd;
          })[0]
        : null);

    const curveLp =
      byId["pump-fun"] ||
      (launchpads.length
        ? launchpads.slice().sort(function (a, b) {
            return a.median_reserve_usd - b.median_reserve_usd;
          })[0]
        : null);

    const headlineEl = $("survival-headline");
    if (headlineEl) {
      if (gradLp && curveLp && gradLp.id !== curveLp.id) {
        headlineEl.textContent =
          "Graduation separates survivors from dust: " +
          gradLp.label +
          " holds " +
          fmtPct(gradLp.survival_10k_pct) +
          " above $10K liquidity vs " +
          fmtPct(curveLp.survival_10k_pct) +
          " on " +
          curveLp.label +
          " curves";
      } else {
        headlineEl.textContent =
          "Across " +
          fmtInt(hm.total_pools) +
          " Solana launchpad pools, " +
          fmtPct(hm.overall_10k_survival_pct) +
          " sustain >= $10K liquidity and " +
          fmtPct(hm.overall_50k_survival_pct) +
          " clear >= $50K depth";
      }
    }

    const deckEl = $("survival-deck");
    if (deckEl) {
      const liftText = hm.graduated_vs_curve_lift_x
        ? Number(hm.graduated_vs_curve_lift_x).toFixed(2) + "x median reserve lift post-graduation"
        : "cross-venue reserve distribution audited live";
      deckEl.textContent =
        "Auditing " +
        fmtInt(hm.total_pools) +
        " live Solana pools across " +
        fmtInt(hm.launchpad_count) +
        " launchpad cohorts (" +
        fmtInt(hm.on_chain_verified_pools) +
        " RPC-verified at slot #" +
        fmtInt(study.solana_slot) +
        "): " +
        liftText +
        ", while " +
        fmtInt(hm.dump_alert_pool_count) +
        " pools trigger buy-flow collapse or crash alerts.";
    }

    const stampEl = $("survival-rpc-stamp");
    if (stampEl) {
      stampEl.innerHTML =
        '<span class="verified-dot" aria-hidden="true"></span>' +
        "<span>" +
        escapeHtml(fmtInt(hm.on_chain_verified_pools) + "/" + fmtInt(hm.total_pools)) +
        " MAINNET RPC VERIFIED</span>";
    }

    const dumpPct =
      hm.total_pools > 0 ? (Number(hm.dump_alert_pool_count || 0) / Number(hm.total_pools)) * 100 : 0;

    $("kpi-total-pools").textContent = fmtInt(hm.total_pools);
    $("kpi-verified-pools").textContent = fmtInt(hm.on_chain_verified_pools) + " on-chain verified";
    $("kpi-survival-10k").textContent = fmtPct(hm.overall_10k_survival_pct);
    $("kpi-survival-50k").textContent = fmtPct(hm.overall_50k_survival_pct) + " >= $50K depth";
    $("kpi-grad-lift").textContent = Number(hm.graduated_vs_curve_lift_x || 0).toFixed(2) + "x";
    $("kpi-dump-alerts").textContent = fmtInt(hm.dump_alert_pool_count);
    $("kpi-dump-share").textContent = dumpPct.toFixed(1) + "% of audited cohort";

    renderLaunchpadFilterPills();
    renderLaunchpadChart();
    renderAgeBucketChart();
    renderPoolTable();
  }

  function renderLaunchpadFilterPills() {
    const container = $("launchpad-filter-pills");
    if (!container || !state.study) return;

    const launchpads = state.study.launchpads || [];
    const totalCount = (state.study.pools || []).length;

    const pills = [
      { id: "all", label: "All (" + totalCount + ")" },
    ];
    launchpads.forEach(function (lp) {
      pills.push({
        id: lp.id,
        label: lp.label + " (" + lp.pool_count + ")",
      });
    });

    container.innerHTML = pills
      .map(function (p) {
        const active = state.poolLaunchpadFilter === p.id ? " is-active" : "";
        return (
          '<button type="button" class="pill-btn' +
          active +
          '" data-lp-filter="' +
          escapeHtml(p.id) +
          '">' +
          escapeHtml(p.label) +
          "</button>"
        );
      })
      .join("");
  }

  function renderLaunchpadChart() {
    const container = $("chart-launchpads");
    if (!container || !state.study) return;
    const launchpads = state.study.launchpads || [];
    if (!launchpads.length) {
      container.innerHTML = '<div class="empty-cell">No launchpad cohort data available.</div>';
      return;
    }

    const rowHeight = 42;
    const topPad = 24;
    const bottomPad = 20;
    const svgW = 700;
    const svgH = topPad + launchpads.length * rowHeight + bottomPad;

    const barX = 182;
    const barMaxW = 310;
    const medColX = 592;
    const buyColX = 688;

    const ticks = [0, 25, 50, 75, 100];
    let svg = '<svg class="editorial-svg" viewBox="0 0 ' + svgW + " " + svgH + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Liquidity survival rates by Solana launchpad">';

    // Column headers
    svg += '<text x="6" y="14" fill="var(--ink-muted)" font-size="9.5" font-weight="700" letter-spacing="0.08em">LAUNCHPAD / STAGE</text>';
    svg += '<text x="' + barX + '" y="14" fill="var(--ink-muted)" font-size="9.5" font-weight="700" letter-spacing="0.08em">LIQUIDITY SURVIVAL (%)</text>';
    svg += '<text x="' + medColX + '" y="14" text-anchor="end" fill="var(--ink-muted)" font-size="9.5" font-weight="700" letter-spacing="0.08em">MED. RESERVE</text>';
    svg += '<text x="' + buyColX + '" y="14" text-anchor="end" fill="var(--ink-muted)" font-size="9.5" font-weight="700" letter-spacing="0.08em">AVG BUY %</text>';
    svg += '<line x1="0" y1="20" x2="' + svgW + '" y2="20" stroke="var(--rule)" stroke-width="1" />';

    // Vertical grid lines
    const gridBottom = topPad + launchpads.length * rowHeight;
    ticks.forEach(function (t) {
      const gx = barX + (barMaxW * t) / 100;
      svg +=
        '<line x1="' +
        gx.toFixed(1) +
        '" y1="' +
        topPad +
        '" x2="' +
        gx.toFixed(1) +
        '" y2="' +
        gridBottom +
        '" stroke="var(--chart-grid)" stroke-width="1" stroke-dasharray="' +
        (t === 0 ? "none" : "2,2") +
        '" />';
      svg +=
        '<text x="' +
        gx.toFixed(1) +
        '" y="' +
        (gridBottom + 14) +
        '" text-anchor="middle" fill="var(--ink-muted)" font-size="9.5" font-family="var(--font-mono)">' +
        t +
        "%</text>";
    });

    // Launchpad rows
    launchpads.forEach(function (lp, idx) {
      const y = topPad + idx * rowHeight;
      const isSelected = state.poolLaunchpadFilter === lp.id;
      const pct10 = Math.max(0, Math.min(100, Number(lp.survival_10k_pct || 0)));
      const pct50 = Math.max(0, Math.min(100, Number(lp.survival_50k_pct || 0)));
      const w10 = (barMaxW * pct10) / 100;
      const w50 = (barMaxW * pct50) / 100;

      svg +=
        '<g class="svg-row' +
        (isSelected ? " is-selected" : "") +
        '" role="button" tabindex="0" data-lp-row="' +
        escapeHtml(lp.id) +
        '" aria-label="Filter ledger by ' +
        escapeHtml(lp.label) +
        '">';
      svg += '<rect class="svg-row-bg" x="0" y="' + y + '" width="' + svgW + '" height="' + rowHeight + '" />';
      if (isSelected) {
        svg += '<rect x="0" y="' + y + '" width="3" height="' + rowHeight + '" fill="var(--accent)" />';
      }

      // Label + stage/count
      svg +=
        '<text x="8" y="' +
        (y + 17) +
        '" fill="var(--ink)" font-size="11.5" font-weight="700">' +
        escapeHtml(truncateText(lp.label, 21)) +
        "</text>";
      svg +=
        '<text x="8" y="' +
        (y + 31) +
        '" fill="var(--ink-muted)" font-size="9.5">' +
        escapeHtml(truncateText(lp.stage, 16) + " \u00b7 n=" + lp.pool_count) +
        "</text>";

      // Upper bar: >= $10K (Cobalt)
      const bar1Y = y + 7;
      svg += '<rect x="' + barX + '" y="' + bar1Y + '" width="' + barMaxW + '" height="11" fill="var(--chart-track)" rx="1" />';
      if (w10 > 0) {
        svg += '<rect x="' + barX + '" y="' + bar1Y + '" width="' + Math.max(2, w10).toFixed(1) + '" height="11" fill="var(--cobalt)" rx="1" />';
      }
      const label10Inside = pct10 >= 84;
      const label10X = label10Inside ? barX + w10 - 5 : barX + w10 + 5;
      svg +=
        '<text x="' +
        label10X.toFixed(1) +
        '" y="' +
        (bar1Y + 9) +
        '" text-anchor="' +
        (label10Inside ? "end" : "start") +
        '" fill="' +
        (label10Inside ? "#FFFFFF" : "var(--ink)") +
        '" font-size="9.5" font-weight="700" font-family="var(--font-mono)">' +
        pct10.toFixed(1) +
        "%</text>";

      // Lower bar: >= $50K (Vermilion)
      const bar2Y = y + 22;
      svg += '<rect x="' + barX + '" y="' + bar2Y + '" width="' + barMaxW + '" height="9" fill="var(--chart-track)" rx="1" />';
      if (w50 > 0) {
        svg += '<rect x="' + barX + '" y="' + bar2Y + '" width="' + Math.max(2, w50).toFixed(1) + '" height="9" fill="var(--accent)" rx="1" />';
      }
      const label50Inside = pct50 >= 84;
      const label50X = label50Inside ? barX + w50 - 5 : barX + w50 + 5;
      svg +=
        '<text x="' +
        label50X.toFixed(1) +
        '" y="' +
        (bar2Y + 8) +
        '" text-anchor="' +
        (label50Inside ? "end" : "start") +
        '" fill="' +
        (label50Inside ? "#FFFFFF" : "var(--ink-muted)") +
        '" font-size="9" font-weight="600" font-family="var(--font-mono)">' +
        pct50.toFixed(1) +
        "%</text>";

      // Median reserve column
      svg +=
        '<text x="' +
        medColX +
        '" y="' +
        (y + 19) +
        '" text-anchor="end" fill="var(--ink)" font-size="11.5" font-weight="700" font-family="var(--font-mono)">' +
        escapeHtml(fmtUsdCompact(lp.median_reserve_usd)) +
        "</text>";
      svg +=
        '<text x="' +
        medColX +
        '" y="' +
        (y + 32) +
        '" text-anchor="end" fill="var(--ink-muted)" font-size="9" font-family="var(--font-mono)">Vol ' +
        escapeHtml(fmtUsdCompact(lp.total_volume_24h_usd)) +
        "</text>";

      // Avg Buy Ratio column
      const buyRatio = Number(lp.avg_buy_ratio_pct || 0);
      const buyTone =
        buyRatio < 35 ? "var(--accent)" : buyRatio >= 55 ? "var(--positive)" : "var(--ink-body)";
      svg +=
        '<text x="' +
        buyColX +
        '" y="' +
        (y + 19) +
        '" text-anchor="end" fill="' +
        buyTone +
        '" font-size="11" font-weight="700" font-family="var(--font-mono)">' +
        buyRatio.toFixed(1) +
        "%</text>";
      svg +=
        '<text x="' +
        buyColX +
        '" y="' +
        (y + 32) +
        '" text-anchor="end" fill="var(--ink-muted)" font-size="9" font-family="var(--font-mono)">' +
        lp.dump_alert_count +
        " dump</text>";

      if (idx < launchpads.length - 1) {
        svg += '<line x1="0" y1="' + (y + rowHeight) + '" x2="' + svgW + '" y2="' + (y + rowHeight) + '" stroke="var(--rule)" stroke-width="0.8" />';
      }
      svg += "</g>";
    });

    svg += "</svg>";
    container.innerHTML = svg;
  }

  function renderAgeBucketChart() {
    const container = $("chart-age-buckets");
    if (!container || !state.study) return;
    const buckets = state.study.age_buckets || [];
    if (!buckets.length) {
      container.innerHTML = '<div class="empty-cell">No age-bucket retention data available.</div>';
      return;
    }

    const svgW = 700;
    const svgH = 204;
    const left = 40;
    const right = 682;
    const top = 22;
    const bottom = 160;
    const plotW = right - left;
    const plotH = bottom - top;

    let svg = '<svg class="editorial-svg" viewBox="0 0 ' + svgW + " " + svgH + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Age-bucket liquidity survival and buy pressure decay">';

    // Horizontal grid lines (0% .. 100%)
    [0, 25, 50, 75, 100].forEach(function (pct) {
      const y = bottom - (plotH * pct) / 100;
      svg +=
        '<line x1="' +
        left +
        '" y1="' +
        y.toFixed(1) +
        '" x2="' +
        right +
        '" y2="' +
        y.toFixed(1) +
        '" stroke="' +
        (pct === 0 ? "var(--rule-strong)" : "var(--chart-grid)") +
        '" stroke-width="' +
        (pct === 0 ? "1.1" : "1") +
        '" stroke-dasharray="' +
        (pct === 0 ? "none" : "2,2") +
        '" />';
      svg +=
        '<text x="' +
        (left - 6) +
        '" y="' +
        (y + 3.5).toFixed(1) +
        '" text-anchor="end" fill="var(--ink-muted)" font-size="9.5" font-family="var(--font-mono)">' +
        pct +
        "%</text>";
    });

    const stepW = plotW / buckets.length;
    const barW = Math.min(26, stepW * 0.24);
    const barGap = 5;
    const linePoints = [];

    buckets.forEach(function (b, idx) {
      const cx = left + stepW * idx + stepW / 2;
      const p10 = Math.max(0, Math.min(100, Number(b.survival_10k_pct || 0)));
      const p50 = Math.max(0, Math.min(100, Number(b.survival_50k_pct || 0)));
      const buy = Math.max(0, Math.min(100, Number(b.avg_buy_ratio_pct || 0)));

      const h10 = (plotH * p10) / 100;
      const h50 = (plotH * p50) / 100;
      const x10 = cx - barW - barGap / 2;
      const x50 = cx + barGap / 2;
      const y10 = bottom - h10;
      const y50 = bottom - h50;

      // Bars
      if (h10 > 0) {
        svg += '<rect x="' + x10.toFixed(1) + '" y="' + y10.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + h10.toFixed(1) + '" fill="var(--cobalt)" opacity="0.9" rx="1" />';
      }
      if (h50 > 0) {
        svg += '<rect x="' + x50.toFixed(1) + '" y="' + y50.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + h50.toFixed(1) + '" fill="var(--accent)" opacity="0.9" rx="1" />';
      }

      // Bar top readouts cleanly above each bar (including 100% bars)
      if (b.pool_count > 0) {
        svg +=
          '<text x="' +
          (x10 + barW / 2).toFixed(1) +
          '" y="' +
          Math.max(12, y10 - 4).toFixed(1) +
          '" text-anchor="middle" fill="var(--cobalt)" font-size="8.5" font-weight="700" font-family="var(--font-mono)">' +
          Math.round(p10) +
          "%</text>";
        svg +=
          '<text x="' +
          (x50 + barW / 2).toFixed(1) +
          '" y="' +
          Math.max(12, y50 - 4).toFixed(1) +
          '" text-anchor="middle" fill="var(--accent)" font-size="8.5" font-weight="700" font-family="var(--font-mono)">' +
          Math.round(p50) +
          "%</text>";
      }

      // X-axis bucket label + pool count & median reserve
      svg +=
        '<text x="' +
        cx.toFixed(1) +
        '" y="' +
        (bottom + 16) +
        '" text-anchor="middle" fill="var(--ink)" font-size="10.5" font-weight="700">' +
        escapeHtml(b.bucket) +
        "</text>";
      svg +=
        '<text x="' +
        cx.toFixed(1) +
        '" y="' +
        (bottom + 30) +
        '" text-anchor="middle" fill="var(--ink-muted)" font-size="9" font-family="var(--font-mono)">' +
        "n=" +
        b.pool_count +
        " \u00b7 " +
        escapeHtml(fmtUsdCompact(b.median_reserve_usd)) +
        "</text>";

      if (b.pool_count > 0) {
        const py = bottom - (plotH * buy) / 100;
        linePoints.push({ x: cx, y: py, val: buy, y10: y10, y50: y50 });
      }
    });

    // Avg Buy Ratio polyline
    if (linePoints.length > 1) {
      const pts = linePoints
        .map(function (pt) {
          return pt.x.toFixed(1) + "," + pt.y.toFixed(1);
        })
        .join(" ");
      svg += '<polyline points="' + pts + '" fill="none" stroke="var(--ink)" stroke-width="2" />';
    }

    linePoints.forEach(function (pt) {
      svg +=
        '<circle cx="' +
        pt.x.toFixed(1) +
        '" cy="' +
        pt.y.toFixed(1) +
        '" r="3.8" fill="var(--surface)" stroke="var(--ink)" stroke-width="2" />';
      // Place buy-ratio badge cleanly clear of bar tops with opaque editorial pill
      const nearBarTop = Math.abs(pt.y - pt.y10) < 16 || Math.abs(pt.y - pt.y50) < 16;
      const labelY = nearBarTop ? Math.min(bottom - 6, pt.y + 16) : Math.max(top + 10, pt.y - 8);
      const pillW = 28;
      const pillH = 13;
      svg +=
        '<rect x="' +
        (pt.x - pillW / 2).toFixed(1) +
        '" y="' +
        (labelY - 9.8).toFixed(1) +
        '" width="' +
        pillW +
        '" height="' +
        pillH +
        '" rx="2" fill="var(--surface)" stroke="var(--rule)" stroke-width="0.9" />';
      svg +=
        '<text x="' +
        pt.x.toFixed(1) +
        '" y="' +
        labelY.toFixed(1) +
        '" text-anchor="middle" fill="var(--ink)" font-size="8.8" font-weight="700" font-family="var(--font-mono)">' +
        pt.val.toFixed(0) +
        "%</text>";
    });

    svg += "</svg>";
    container.innerHTML = svg;
  }

  function renderPoolTable() {
    const tbody = $("pool-table-body");
    const counter = $("pool-match-counter");
    const clearBtn = $("btn-pool-clear");
    if (!tbody || !state.study) return;

    const allPools = state.study.pools || [];
    const needle = state.poolSearch.trim().toLowerCase();

    const filtered = allPools
      .filter(function (p) {
        if (state.poolLaunchpadFilter !== "all" && p.launchpad_id !== state.poolLaunchpadFilter) {
          return false;
        }
        if (state.poolDumpOnly && !p.is_dump_alert) {
          return false;
        }
        if (needle) {
          const hay = (
            (p.name || "") +
            " " +
            (p.base_symbol || "") +
            " " +
            (p.quote_symbol || "") +
            " " +
            (p.launchpad_label || "") +
            " " +
            (p.pool_address || "")
          ).toLowerCase();
          if (hay.indexOf(needle) === -1) return false;
        }
        return true;
      })
      .sort(function (a, b) {
        return Number(b.reserve_usd || 0) - Number(a.reserve_usd || 0);
      });

    const hasActiveFilter =
      state.poolLaunchpadFilter !== "all" || state.poolDumpOnly || needle.length > 0;
    if (clearBtn) clearBtn.disabled = !hasActiveFilter;

    if (counter) {
      counter.textContent = filtered.length + " / " + allPools.length + " pools";
    }

    if (!filtered.length) {
      tbody.innerHTML =
        '<tr><td colspan="6" class="empty-cell">No pools match the current filters. Use Clear to restore the full audited cohort.</td></tr>';
      return;
    }

    tbody.innerHTML = filtered
      .map(function (p) {
        let statusTag = '<span class="tag tag-thin">Thin</span>';
        if (p.is_dump_alert) {
          statusTag = '<span class="tag tag-dump">Dump Alert</span>';
        } else if (p.is_survived_50k) {
          statusTag = '<span class="tag tag-survived-50k">Survived $50K</span>';
        } else if (p.is_survived_10k) {
          statusTag = '<span class="tag tag-survived-10k">Survived $10K</span>';
        }

        const buyText =
          p.buy_ratio_pct == null ? "\u2014" : Number(p.buy_ratio_pct).toFixed(1) + "%";
        const buyClass =
          p.buy_ratio_pct == null
            ? ""
            : Number(p.buy_ratio_pct) < 25
              ? " tone-accent"
              : Number(p.buy_ratio_pct) >= 55
                ? " tone-positive"
                : "";

        const verifiedDot = p.on_chain_verified
          ? '<span class="verified-dot" aria-label="Verified on Solana Mainnet"></span>'
          : "";

        return (
          "<tr>" +
          '<td class="col-left">' +
          '<div class="pool-name-cell">' +
          '<div class="pool-primary-line">' +
          verifiedDot +
          '<span class="pool-symbol">' +
          escapeHtml(p.name || p.base_symbol + " / " + p.quote_symbol) +
          "</span>" +
          "</div>" +
          '<div class="pool-meta-line">' +
          "<span>" +
          escapeHtml(p.launchpad_label) +
          "</span>" +
          "<span>\u00b7</span>" +
          '<button type="button" class="addr-copy-btn" data-copy-addr="' +
          escapeHtml(p.pool_address) +
          '" aria-label="Copy pool address ' +
          escapeHtml(p.pool_address) +
          '">' +
          escapeHtml(shortenAddress(p.pool_address)) +
          "</button>" +
          "</div>" +
          "</div>" +
          "</td>" +
          '<td class="col-right mono">' +
          escapeHtml(fmtAge(p.age_hours)) +
          "</td>" +
          '<td class="col-right mono">' +
          escapeHtml(fmtUsdCompact(p.reserve_usd)) +
          "</td>" +
          '<td class="col-right mono">' +
          escapeHtml(fmtUsdCompact(p.volume_24h_usd)) +
          "</td>" +
          '<td class="col-right mono' +
          buyClass +
          '">' +
          escapeHtml(buyText) +
          "</td>" +
          '<td class="col-right">' +
          statusTag +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  // ==================== VIEW 2: SOL TREASURY RISK ====================
  function syncSliderToCurrentPrice() {
    const slider = $("sol-stress-slider");
    const readout = $("slider-price-readout");
    const price =
      state.solPriceOverride != null
        ? state.solPriceOverride
        : state.treasury
          ? Number(state.treasury.effective_sol_usd)
          : state.liveSolUsd;
    if (price == null || Number.isNaN(price)) return;

    if (slider) {
      const clamped = Math.max(25, Math.min(200, Math.round(price)));
      slider.value = String(clamped);
    }
    if (readout) {
      readout.textContent = fmtPrice(price);
    }
  }

  function syncScenarioPills() {
    const pills = document.querySelectorAll("#treasury-scenario-pills .pill-btn");
    pills.forEach(function (btn) {
      const isMatch = btn.getAttribute("data-scenario") === state.activeScenario;
      btn.classList.toggle("is-active", isMatch);
    });
  }

  function applyLocalTreasuryPreview(simulatedPrice) {
    // Provides instant 60fps feedback while dragging slider before debounced API confirms.
    if (!state.treasury || !Array.isArray(state.treasury.companies)) return;
    const liveSol = state.liveSolUsd || Number(state.treasury.live_sol_usd || 0);
    const eff = Number(simulatedPrice);
    const deltaPct = liveSol > 0 ? ((eff - liveSol) / liveSol) * 100 : 0;

    let totalVal = 0;
    let discEntry = 0;
    let discCurr = 0;
    let underwater = 0;
    let discCount = 0;

    const previewCompanies = state.treasury.companies.map(function (c) {
      const copy = Object.assign({}, c);
      if (copy.cost_basis_status === "exited") {
        copy.current_value_usd = 0;
        return copy;
      }
      const val = Number(copy.holdings_sol || 0) * eff;
      copy.current_value_usd = val;
      totalVal += val;
      if (copy.cost_basis_status === "disclosed" && copy.entry_value_usd != null) {
        const entry = Number(copy.entry_value_usd);
        const pnl = val - entry;
        copy.unrealized_pnl_usd = pnl;
        copy.unrealized_pnl_pct = entry > 0 ? (pnl / entry) * 100 : 0;
        discCount += 1;
        discEntry += entry;
        discCurr += val;
        if (pnl < 0) underwater += 1;
      }
      return copy;
    });

    const discPnl = discCurr - discEntry;
    const discPnlPct = discEntry > 0 ? (discPnl / discEntry) * 100 : 0;

    state.treasury = Object.assign({}, state.treasury, {
      effective_sol_usd: eff,
      sol_delta_pct: deltaPct,
      summary: Object.assign({}, state.treasury.summary, {
        total_current_value_usd: totalVal,
        disclosed_current_value_usd: discCurr,
        disclosed_unrealized_pnl_usd: discPnl,
        disclosed_unrealized_pnl_pct: discPnlPct,
        underwater_count: underwater,
        above_water_count: Math.max(0, discCount - underwater),
      }),
      companies: previewCompanies,
    });

    renderTreasuryView();
  }

  function renderTreasuryView() {
    const treasury = state.treasury;
    if (!treasury) return;

    const summary = treasury.summary || {};
    const companies = Array.isArray(treasury.companies) ? treasury.companies : [];
    const effSol = Number(treasury.effective_sol_usd || 0);
    const liveSol = Number(treasury.live_sol_usd || effSol);
    const deltaPct = Number(treasury.sol_delta_pct || 0);
    const isSimulated = state.solPriceOverride != null;

    // Macro BTC / ETH context
    const macroEl = $("treasury-macro-context");
    if (macroEl && state.study) {
      const btc = state.study.btc_usd ? fmtUsdCompact(state.study.btc_usd) : "--";
      const eth = state.study.eth_usd ? fmtPrice(state.study.eth_usd) : "--";
      macroEl.textContent = "BTC " + btc + "  |  ETH " + eth;
    }

    // Dynamic editorial headline
    const headlineEl = $("treasury-headline");
    if (headlineEl) {
      const discCount = Number(summary.disclosed_cost_count || 0);
      const uwCount = Number(summary.underwater_count || 0);
      if (uwCount === 0 && discCount > 0) {
        headlineEl.textContent =
          "Above cost basis at " +
          fmtPrice(effSol) +
          " SOL: all " +
          discCount +
          " cost-disclosed public SOL treasuries move into profit";
      } else {
        headlineEl.textContent =
          "Balance-sheet exposure at " +
          fmtPrice(effSol) +
          " SOL: " +
          uwCount +
          " of " +
          discCount +
          " cost-disclosed public SOL treasuries sit underwater";
      }
    }

    const readoutEl = $("slider-price-readout");
    if (readoutEl) {
      readoutEl.textContent = fmtPrice(effSol);
    }

    // KPI strip
    $("kpi-sim-sol").textContent = fmtPrice(effSol);
    $("kpi-sim-delta").textContent = isSimulated
      ? fmtSignedPct(deltaPct, 1) + " vs live " + fmtPrice(liveSol)
      : "Live CoinGecko spot";

    $("kpi-treasury-val").textContent = fmtUsdCompact(summary.total_current_value_usd);
    $("kpi-treasury-sol").textContent =
      fmtSolCompact(summary.total_sol_held) +
      " \u00b7 " +
      Number(summary.supply_dominance_pct || 0).toFixed(2) +
      "% supply";

    const pnlEl = $("kpi-disclosed-pnl");
    const discPnl = Number(summary.disclosed_unrealized_pnl_usd || 0);
    pnlEl.textContent = fmtUsdSignedCompact(discPnl);
    pnlEl.classList.toggle("tone-accent", discPnl < 0);
    pnlEl.classList.toggle("tone-positive", discPnl >= 0);

    $("kpi-disclosed-pnl-pct").textContent =
      fmtSignedPct(summary.disclosed_unrealized_pnl_pct, 1) +
      " on " +
      fmtUsdCompact(summary.disclosed_entry_value_usd) +
      " cost";

    const uwEl = $("kpi-underwater-count");
    uwEl.textContent =
      fmtInt(summary.underwater_count) + " / " + fmtInt(summary.disclosed_cost_count);
    uwEl.classList.toggle("tone-accent", Number(summary.underwater_count || 0) > 0);
    uwEl.classList.toggle("tone-positive", Number(summary.underwater_count || 0) === 0);

    $("kpi-cost-split").textContent =
      fmtInt(summary.undisclosed_cost_count) +
      " undisclosed \u00b7 " +
      fmtInt(summary.exited_count) +
      " exited";

    // Update status pill counts
    const statusCounts = {
      all: companies.length,
      disclosed: summary.disclosed_cost_count || 0,
      undisclosed: summary.undisclosed_cost_count || 0,
      exited: summary.exited_count || 0,
    };
    const statusLabels = {
      all: "All (" + statusCounts.all + ")",
      disclosed: "Disclosed Cost (" + statusCounts.disclosed + ")",
      undisclosed: "Undisclosed (" + statusCounts.undisclosed + ")",
      exited: "Exited (" + statusCounts.exited + ")",
    };
    document.querySelectorAll("#treasury-status-pills .pill-btn").forEach(function (btn) {
      const st = btn.getAttribute("data-status");
      if (statusLabels[st]) btn.textContent = statusLabels[st];
      btn.classList.toggle("is-active", st === state.treasuryStatusFilter);
    });

    syncScenarioPills();
    renderTreasuryChart();
    renderNarrativePulse();
    renderTreasuryTable();
  }

  function renderTreasuryChart() {
    const container = $("chart-treasury");
    if (!container || !state.treasury) return;

    const disclosed = (state.treasury.companies || [])
      .filter(function (c) {
        return c.cost_basis_status === "disclosed" && c.entry_value_usd != null;
      })
      .sort(function (a, b) {
        return Number(b.entry_value_usd || 0) - Number(a.entry_value_usd || 0);
      });

    if (!disclosed.length) {
      container.innerHTML = '<div class="empty-cell">No disclosed-cost public SOL treasury entries found.</div>';
      return;
    }

    const maxUsd = disclosed.reduce(function (acc, c) {
      return Math.max(acc, Number(c.entry_value_usd || 0), Number(c.current_value_usd || 0));
    }, 1);

    const rowHeight = 36;
    const topPad = 22;
    const bottomPad = 14;
    const svgW = 640;
    const svgH = topPad + disclosed.length * rowHeight + bottomPad;

    const barX = 176;
    const barMaxW = 286;
    const pnlX = 550;
    const beX = 634;

    let svg = '<svg class="editorial-svg" viewBox="0 0 ' + svgW + " " + svgH + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Disclosed-cost public SOL treasuries entry cost versus simulated value">';

    svg += '<text x="6" y="13" fill="var(--ink-muted)" font-size="9" font-weight="700" letter-spacing="0.08em">DISCLOSED TREASURY</text>';
    svg += '<text x="' + barX + '" y="13" fill="var(--ink-muted)" font-size="9" font-weight="700" letter-spacing="0.08em">COST BASIS VS SIMULATED VALUE</text>';
    svg += '<text x="' + pnlX + '" y="13" text-anchor="end" fill="var(--ink-muted)" font-size="9" font-weight="700" letter-spacing="0.08em">UNREALIZED</text>';
    svg += '<text x="' + beX + '" y="13" text-anchor="end" fill="var(--ink-muted)" font-size="9" font-weight="700" letter-spacing="0.08em">BREAKEVEN</text>';
    svg += '<line x1="0" y1="18" x2="' + svgW + '" y2="18" stroke="var(--rule)" stroke-width="1" />';

    disclosed.forEach(function (c, idx) {
      const y = topPad + idx * rowHeight;
      const isSelected = state.selectedCompanyName === c.name;
      const entryW = (barMaxW * Number(c.entry_value_usd || 0)) / maxUsd;
      const currW = (barMaxW * Number(c.current_value_usd || 0)) / maxUsd;
      const pnlPct = Number(c.unrealized_pnl_pct || 0);
      const isUnderwater = Number(c.unrealized_pnl_usd || 0) < 0;
      const valFill = isUnderwater ? "var(--accent)" : "var(--positive)";

      svg +=
        '<g class="svg-row' +
        (isSelected ? " is-selected" : "") +
        '" role="button" tabindex="0" data-company-row="' +
        escapeHtml(c.name) +
        '" aria-label="Highlight ' +
        escapeHtml(c.name) +
        ' in treasury table">';
      svg += '<rect class="svg-row-bg" x="0" y="' + y + '" width="' + svgW + '" height="' + rowHeight + '" />';
      if (isSelected) {
        svg += '<rect x="0" y="' + y + '" width="3" height="' + rowHeight + '" fill="var(--accent)" />';
      }

      svg +=
        '<text x="8" y="' +
        (y + 15) +
        '" fill="var(--ink)" font-size="11" font-weight="700">' +
        escapeHtml(truncateText(c.name, 22)) +
        "</text>";
      svg +=
        '<text x="8" y="' +
        (y + 28) +
        '" fill="var(--ink-muted)" font-size="9" font-family="var(--font-mono)">' +
        escapeHtml((c.symbol || "--") + " \u00b7 " + fmtSolCompact(c.holdings_sol)) +
        "</text>";

      // Entry bar
      svg += '<rect x="' + barX + '" y="' + (y + 6) + '" width="' + barMaxW + '" height="9" fill="var(--chart-track)" rx="1" />';
      svg += '<rect x="' + barX + '" y="' + (y + 6) + '" width="' + Math.max(2, entryW).toFixed(1) + '" height="9" fill="var(--bar-entry)" rx="1" />';

      // Simulated current value bar
      svg += '<rect x="' + barX + '" y="' + (y + 18) + '" width="' + barMaxW + '" height="10" fill="var(--chart-track)" rx="1" />';
      svg += '<rect x="' + barX + '" y="' + (y + 18) + '" width="' + Math.max(2, currW).toFixed(1) + '" height="10" fill="' + valFill + '" rx="1" />';

      // PnL % & compact value
      svg +=
        '<text x="' +
        pnlX +
        '" y="' +
        (y + 16) +
        '" text-anchor="end" fill="' +
        valFill +
        '" font-size="11" font-weight="700" font-family="var(--font-mono)">' +
        escapeHtml(fmtSignedPct(pnlPct, 1)) +
        "</text>";
      svg +=
        '<text x="' +
        pnlX +
        '" y="' +
        (y + 28) +
        '" text-anchor="end" fill="var(--ink-muted)" font-size="8.8" font-family="var(--font-mono)">' +
        escapeHtml(fmtUsdCompact(c.current_value_usd)) +
        "</text>";

      // Breakeven SOL price
      svg +=
        '<text x="' +
        beX +
        '" y="' +
        (y + 16) +
        '" text-anchor="end" fill="var(--ink)" font-size="10.5" font-weight="600" font-family="var(--font-mono)">' +
        escapeHtml(fmtPrice(c.breakeven_sol_price)) +
        "</text>";
      svg +=
        '<text x="' +
        beX +
        '" y="' +
        (y + 28) +
        '" text-anchor="end" fill="var(--ink-muted)" font-size="8.5" font-family="var(--font-mono)">' +
        escapeHtml("Cost " + fmtUsdCompact(c.entry_value_usd)) +
        "</text>";

      if (idx < disclosed.length - 1) {
        svg += '<line x1="0" y1="' + (y + rowHeight) + '" x2="' + svgW + '" y2="' + (y + rowHeight) + '" stroke="var(--rule)" stroke-width="0.75" />';
      }
      svg += "</g>";
    });

    svg += "</svg>";
    container.innerHTML = svg;
  }

  function renderNarrativePulse() {
    const container = $("narrative-pulse-list");
    if (!container || !state.study) return;
    const rows = state.study.narrative_pulse || [];
    if (!rows.length) {
      container.innerHTML = '<div class="empty-cell">No Solana category pulse rows available.</div>';
      return;
    }

    const maxTurnover = rows.reduce(function (acc, item) {
      return Math.max(acc, Number(item.volume_to_mcap_pct || 0));
    }, 1);

    container.innerHTML = rows
      .map(function (item) {
        const turnover = Number(item.volume_to_mcap_pct || 0);
        const widthPct = Math.max(4, Math.min(100, (turnover / maxTurnover) * 100));
        const delta = Number(item.change_24h_pct || 0);
        const deltaTone = delta >= 0 ? "tone-positive" : "tone-accent";
        return (
          '<div class="narrative-row">' +
          '<div class="narrative-name">' +
          escapeHtml(item.name) +
          "</div>" +
          '<div class="narrative-mcap mono">' +
          escapeHtml(fmtUsdCompact(item.market_cap_usd)) +
          "</div>" +
          '<div class="narrative-bar-track" aria-label="24h turnover ' +
          escapeHtml(turnover.toFixed(1) + "%") +
          '">' +
          '<div class="narrative-bar-fill" style="width:' +
          widthPct.toFixed(1) +
          '%"></div>' +
          "</div>" +
          '<div class="narrative-delta mono ' +
          deltaTone +
          '">' +
          escapeHtml(fmtSignedPct(delta, 1)) +
          "</div>" +
          "</div>"
        );
      })
      .join("");
  }

  function renderTreasuryTable() {
    const tbody = $("treasury-table-body");
    const counter = $("treasury-match-counter");
    const clearBtn = $("btn-treasury-clear");
    if (!tbody || !state.treasury) return;

    const allCompanies = state.treasury.companies || [];
    const needle = state.treasurySearch.trim().toLowerCase();

    const filtered = allCompanies.filter(function (c) {
      if (state.treasuryStatusFilter !== "all" && c.cost_basis_status !== state.treasuryStatusFilter) {
        return false;
      }
      if (needle) {
        const hay = ((c.name || "") + " " + (c.symbol || "") + " " + (c.country || "")).toLowerCase();
        if (hay.indexOf(needle) === -1) return false;
      }
      return true;
    });

    const hasActiveFilter =
      state.treasuryStatusFilter !== "all" ||
      needle.length > 0 ||
      state.selectedCompanyName !== null;
    if (clearBtn) clearBtn.disabled = !hasActiveFilter;

    if (counter) {
      counter.textContent = filtered.length + " / " + allCompanies.length + " firms";
    }

    if (!filtered.length) {
      tbody.innerHTML =
        '<tr><td colspan="7" class="empty-cell">No treasury companies match the active filter.</td></tr>';
      return;
    }

    tbody.innerHTML = filtered
      .map(function (c) {
        const status = c.cost_basis_status;
        const isHighlighted = state.selectedCompanyName === c.name;

        let avgEntryCell = '<span class="tag tag-undisclosed">Undisclosed</span>';
        let pnlCell = "\u2014";
        let pnlClass = "";
        let breakevenCell = "\u2014";
        let valueCell = fmtUsdCompact(c.current_value_usd);

        if (status === "disclosed" && c.avg_cost_per_sol != null) {
          avgEntryCell = escapeHtml(fmtPrice(c.avg_cost_per_sol));
          const pnlPct = Number(c.unrealized_pnl_pct || 0);
          pnlCell = escapeHtml(fmtSignedPct(pnlPct, 1));
          pnlClass = Number(c.unrealized_pnl_usd || 0) < 0 ? " tone-accent" : " tone-positive";
          breakevenCell =
            c.breakeven_sol_price != null ? escapeHtml(fmtPrice(c.breakeven_sol_price)) : "\u2014";
        } else if (status === "exited") {
          avgEntryCell = '<span class="tag tag-exited">Exited</span>';
          valueCell = "\u2014";
        }

        const metaParts = [];
        if (c.symbol) metaParts.push(c.symbol);
        if (c.country) metaParts.push(c.country);

        return (
          '<tr class="' +
          (isHighlighted ? "is-highlighted" : "") +
          '">' +
          '<td class="col-left">' +
          '<div class="company-cell">' +
          '<span class="company-name">' +
          escapeHtml(c.name) +
          "</span>" +
          '<span class="company-meta mono">' +
          escapeHtml(metaParts.join(" \u00b7 ") || "Public Entity") +
          "</span>" +
          "</div>" +
          "</td>" +
          '<td class="col-right mono">' +
          escapeHtml(fmtInt(c.holdings_sol)) +
          "</td>" +
          '<td class="col-right mono">' +
          escapeHtml(Number(c.pct_of_total_supply || 0).toFixed(2) + "%") +
          "</td>" +
          '<td class="col-right mono">' +
          escapeHtml(valueCell) +
          "</td>" +
          '<td class="col-right mono">' +
          avgEntryCell +
          "</td>" +
          '<td class="col-right mono' +
          pnlClass +
          '">' +
          pnlCell +
          "</td>" +
          '<td class="col-right mono">' +
          breakevenCell +
          "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  // ==================== VIEW 3: EMBEDS & BRIEF ====================
  function getActiveEmbedPayload() {
    const cardId = state.activeCardId;
    const embeds = (state.brief && state.brief.embeds) || {};
    const fromBrief = embeds[cardId];

    const solSuffix =
      cardId === "treasury_risk" && state.solPriceOverride != null
        ? "?sol_price_override=" + encodeURIComponent(state.solPriceOverride.toFixed(2))
        : "";

    const origin = window.location.origin;
    const localEmbedPath = "/embed/" + cardId + solSuffix;
    const localPngPath = "/api/cards/" + cardId + ".png" + solSuffix;

    const fullEmbedUrl = (fromBrief && fromBrief.embed_url) || origin + localEmbedPath;
    const fullPngUrl = (fromBrief && fromBrief.png_url) || origin + localPngPath;
    const cardTitle = CARD_LABELS[cardId] || cardId;

    const iframeHtml =
      (fromBrief && fromBrief.iframe_html) ||
      '<iframe src="' +
        fullEmbedUrl +
        '" width="100%" height="460" style="border:1px solid #DCD8CE;border-radius:4px;" loading="lazy"></iframe>';

    const markdownEmbed =
      (fromBrief && fromBrief.markdown_embed) ||
      "![" + cardTitle + " \u2014 Data provided by CoinGecko & GeckoTerminal](" + fullPngUrl + ")";

    return {
      cardId: cardId,
      localEmbedPath: localEmbedPath,
      localPngPath: localPngPath,
      embedUrl: fullEmbedUrl,
      pngUrl: fullPngUrl,
      iframeHtml: iframeHtml,
      markdownEmbed: markdownEmbed,
    };
  }

  function syncEmbedPreview() {
    const info = getActiveEmbedPayload();

    const iframeEl = $("embed-live-iframe");
    const pngEl = $("embed-live-png");
    const dlLink = $("btn-download-png");
    const openLink = $("btn-open-embed");
    const snippetEl = $("embed-snippet-code");
    const snippetLabel = $("snippet-label");

    if (dlLink) {
      dlLink.setAttribute("href", info.localPngPath);
      dlLink.setAttribute("download", "launchlens-" + info.cardId + ".png");
    }
    if (openLink) {
      openLink.setAttribute("href", info.localEmbedPath);
    }

    if (state.previewMode === "iframe") {
      if (iframeEl) {
        iframeEl.classList.remove("is-hidden");
        if (iframeEl.getAttribute("src") !== info.localEmbedPath) {
          iframeEl.setAttribute("src", info.localEmbedPath);
        }
      }
      if (pngEl) pngEl.classList.add("is-hidden");
    } else {
      if (iframeEl) iframeEl.classList.add("is-hidden");
      if (pngEl) {
        pngEl.classList.remove("is-hidden");
        if (pngEl.getAttribute("src") !== info.localPngPath) {
          pngEl.setAttribute("src", info.localPngPath);
        }
      }
    }

    if (snippetEl) {
      snippetEl.textContent =
        state.snippetMode === "markdown" ? info.markdownEmbed : info.iframeHtml;
    }
    if (snippetLabel) {
      snippetLabel.textContent =
        state.snippetMode === "markdown"
          ? "EMBED CODE  /  MARKDOWN PUBLICATION IMAGE"
          : "EMBED CODE  /  RESPONSIVE IFRAME HTML";
    }

    document.querySelectorAll("#embed-card-tabs .pill-btn").forEach(function (btn) {
      const isMatch = btn.getAttribute("data-card") === state.activeCardId;
      btn.classList.toggle("is-active", isMatch);
      btn.setAttribute("aria-selected", isMatch ? "true" : "false");
    });

    const iframeBtn = $("btn-preview-iframe");
    const pngBtn = $("btn-preview-png");
    if (iframeBtn) iframeBtn.classList.toggle("is-active", state.previewMode === "iframe");
    if (pngBtn) pngBtn.classList.toggle("is-active", state.previewMode === "png");

    const htmlBtn = $("btn-snippet-html");
    const mdBtn = $("btn-snippet-md");
    if (htmlBtn) htmlBtn.classList.toggle("is-active", state.snippetMode === "iframe");
    if (mdBtn) mdBtn.classList.toggle("is-active", state.snippetMode === "markdown");
  }

  function renderEmbedsAndBriefView() {
    const brief = state.brief;
    if (!brief) return;

    const headlineEl = $("brief-headline");
    if (headlineEl && brief.headline) {
      headlineEl.textContent = brief.headline;
    }

    const genEl = $("brief-generated-at");
    if (genEl) {
      genEl.textContent = fmtUtcShort(brief.generated_at_utc);
    }

    const solCtxEl = $("brief-sol-context");
    if (solCtxEl && state.treasury) {
      const eff = Number(state.treasury.effective_sol_usd || 0);
      solCtxEl.textContent =
        fmtPrice(eff) + (state.solPriceOverride != null ? " (Stress)" : " (Live)");
    }

    // X Thread posts
    const threadPane = $("x-thread-pane");
    const posts = Array.isArray(brief.x_thread) ? brief.x_thread : [];
    if (threadPane) {
      if (!posts.length) {
        threadPane.innerHTML = '<div class="empty-cell">No thread posts returned by /api/brief.</div>';
      } else {
        threadPane.innerHTML = posts
          .map(function (post, idx) {
            const len = post.length;
            const over = len > 280;
            return (
              '<article class="thread-post">' +
              '<div class="thread-post-head">' +
              '<div class="thread-post-meta">' +
              '<span class="thread-index">POST ' +
              (idx + 1) +
              " / " +
              posts.length +
              "</span>" +
              '<span class="char-count mono' +
              (over ? " is-over" : "") +
              '">' +
              len +
              " / 280 chars</span>" +
              "</div>" +
              '<button type="button" class="btn-ghost btn-sm" data-copy-post="' +
              idx +
              '">Copy Post</button>' +
              "</div>" +
              '<p class="thread-post-body">' +
              escapeHtml(post) +
              "</p>" +
              "</article>"
            );
          })
          .join("");
      }
    }

    // Weekly brief insights + markdown
    const insightsEl = $("brief-key-insights");
    const insights = Array.isArray(brief.key_insights) ? brief.key_insights : [];
    if (insightsEl) {
      insightsEl.innerHTML =
        '<div class="brief-insights-title">5 Grounded Editorial Takeaways</div>' +
        '<ul class="brief-insights-list">' +
        insights
          .map(function (item) {
            return "<li>" + escapeHtml(item) + "</li>";
          })
          .join("") +
        "</ul>";
    }

    const mdText = brief.weekly_note_markdown || "";
    const mdPre = $("brief-markdown-text");
    if (mdPre) mdPre.textContent = mdText;

    const wcEl = $("brief-word-count");
    if (wcEl) {
      const words = mdText.trim() ? mdText.trim().split(/\s+/).length : 0;
      wcEl.textContent = words + " words";
    }

    syncPublishMode();
    if (state.activeView === "embeds") {
      syncEmbedPreview();
    } else {
      // Keep download/open links and snippet code fresh even before visiting View 3.
      const info = getActiveEmbedPayload();
      const snippetEl = $("embed-snippet-code");
      if (snippetEl) {
        snippetEl.textContent =
          state.snippetMode === "markdown" ? info.markdownEmbed : info.iframeHtml;
      }
      const dlLink = $("btn-download-png");
      if (dlLink) {
        dlLink.setAttribute("href", info.localPngPath);
        dlLink.setAttribute("download", "launchlens-" + info.cardId + ".png");
      }
      const openLink = $("btn-open-embed");
      if (openLink) openLink.setAttribute("href", info.localEmbedPath);
    }
  }

  function syncPublishMode() {
    const isThread = state.publishMode === "thread";
    const threadBtn = $("btn-copy-mode-thread");
    const briefBtn = $("btn-copy-mode-brief");
    const threadPane = $("x-thread-pane");
    const briefPane = $("weekly-brief-pane");
    const copyLabel = $("copy-publish-all-label");

    if (threadBtn) {
      threadBtn.classList.toggle("is-active", isThread);
      threadBtn.setAttribute("aria-selected", isThread ? "true" : "false");
    }
    if (briefBtn) {
      briefBtn.classList.toggle("is-active", !isThread);
      briefBtn.setAttribute("aria-selected", !isThread ? "true" : "false");
    }
    if (threadPane) threadPane.classList.toggle("is-hidden", !isThread);
    if (briefPane) briefPane.classList.toggle("is-hidden", isThread);
    if (copyLabel) {
      copyLabel.textContent = isThread ? "Copy Full Thread" : "Copy Markdown";
    }
  }

  // ==================== EVENT BINDINGS ====================
  function bindEvents() {
    // Top navigation tabs
    document.querySelectorAll(".section-tab[data-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchView(btn.getAttribute("data-view"));
      });
    });

    // Theme toggle & refresh
    const themeBtn = $("btn-theme-toggle");
    if (themeBtn) themeBtn.addEventListener("click", toggleTheme);

    const refreshBtn = $("btn-refresh");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", function () {
        loadAllData(true);
      });
    }

    const retryBtn = $("btn-retry-load");
    if (retryBtn) {
      retryBtn.addEventListener("click", function () {
        loadAllData(true);
      });
    }

    // View 1: Launchpad filter pills
    const lpPills = $("launchpad-filter-pills");
    if (lpPills) {
      lpPills.addEventListener("click", function (ev) {
        const btn = ev.target.closest("[data-lp-filter]");
        if (!btn) return;
        state.poolLaunchpadFilter = btn.getAttribute("data-lp-filter");
        renderLaunchpadFilterPills();
        renderLaunchpadChart();
        renderPoolTable();
      });
    }

    // View 1: Click launchpad chart row to toggle filter
    const lpChart = $("chart-launchpads");
    if (lpChart) {
      const handleLpChartActivate = function (row) {
        const lpId = row.getAttribute("data-lp-row");
        state.poolLaunchpadFilter = state.poolLaunchpadFilter === lpId ? "all" : lpId;
        renderLaunchpadFilterPills();
        renderLaunchpadChart();
        renderPoolTable();
      };

      lpChart.addEventListener("click", function (ev) {
        const row = ev.target.closest("[data-lp-row]");
        if (row) handleLpChartActivate(row);
      });
      lpChart.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const row = ev.target.closest("[data-lp-row]");
        if (row) {
          ev.preventDefault();
          handleLpChartActivate(row);
        }
      });
    }

    // View 1: Dump alerts toggle, search, clear
    const dumpBtn = $("btn-dump-only");
    if (dumpBtn) {
      dumpBtn.addEventListener("click", function () {
        state.poolDumpOnly = !state.poolDumpOnly;
        dumpBtn.classList.toggle("is-active", state.poolDumpOnly);
        dumpBtn.setAttribute("aria-pressed", state.poolDumpOnly ? "true" : "false");
        renderPoolTable();
      });
    }

    const poolSearch = $("pool-search-input");
    if (poolSearch) {
      poolSearch.addEventListener("input", function () {
        state.poolSearch = poolSearch.value;
        renderPoolTable();
      });
    }

    const poolClear = $("btn-pool-clear");
    if (poolClear) {
      poolClear.addEventListener("click", function () {
        state.poolLaunchpadFilter = "all";
        state.poolDumpOnly = false;
        state.poolSearch = "";
        if (poolSearch) poolSearch.value = "";
        if (dumpBtn) {
          dumpBtn.classList.remove("is-active");
          dumpBtn.setAttribute("aria-pressed", "false");
        }
        renderLaunchpadFilterPills();
        renderLaunchpadChart();
        renderPoolTable();
      });
    }

    // View 1: Copy Solana pool address from table
    const poolTableBody = $("pool-table-body");
    if (poolTableBody) {
      poolTableBody.addEventListener("click", function (ev) {
        const copyBtn = ev.target.closest("[data-copy-addr]");
        if (!copyBtn) return;
        const addr = copyBtn.getAttribute("data-copy-addr");
        copyText(addr, "Copied Solana pool address " + shortenAddress(addr));
      });
    }

    // View 2: Interactive SOL Price Stress-Test Slider
    const slider = $("sol-stress-slider");
    if (slider) {
      slider.addEventListener("input", function () {
        const val = Number(slider.value);
        state.solPriceOverride = val;
        state.activeScenario = null;
        syncScenarioPills();
        applyLocalTreasuryPreview(val);

        window.clearTimeout(state.stressTimer);
        state.stressTimer = window.setTimeout(function () {
          fetchStressScenario(val);
        }, 180);
      });
    }

    // View 2: Instant scenario pills
    const scenarioPills = $("treasury-scenario-pills");
    if (scenarioPills) {
      scenarioPills.addEventListener("click", function (ev) {
        const btn = ev.target.closest("[data-scenario]");
        if (!btn) return;
        const scenario = btn.getAttribute("data-scenario");
        const live = state.liveSolUsd || 85;
        window.clearTimeout(state.stressTimer);

        if (scenario === "spot") {
          state.activeScenario = "spot";
          state.solPriceOverride = null;
          syncScenarioPills();
          syncSliderToCurrentPrice();
          fetchStressScenario(null);
          return;
        }

        let targetPrice = live;
        if (scenario === "crash") {
          targetPrice = Math.max(25, Math.min(200, Math.round(live * 0.7)));
        } else if (scenario === "rally") {
          targetPrice = 120;
        } else if (scenario === "bull") {
          targetPrice = 200;
        }

        state.activeScenario = scenario;
        state.solPriceOverride = targetPrice;
        syncSliderToCurrentPrice();
        syncScenarioPills();
        applyLocalTreasuryPreview(targetPrice);
        fetchStressScenario(targetPrice);
      });
    }

    // View 2: Treasury chart row highlight
    const treasuryChart = $("chart-treasury");
    if (treasuryChart) {
      const handleCompanyActivate = function (row) {
        const name = row.getAttribute("data-company-row");
        state.selectedCompanyName = state.selectedCompanyName === name ? null : name;
        renderTreasuryChart();
        renderTreasuryTable();
      };
      treasuryChart.addEventListener("click", function (ev) {
        const row = ev.target.closest("[data-company-row]");
        if (row) handleCompanyActivate(row);
      });
      treasuryChart.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const row = ev.target.closest("[data-company-row]");
        if (row) {
          ev.preventDefault();
          handleCompanyActivate(row);
        }
      });
    }

    // View 2: Status filter pills, search, clear
    const statusPills = $("treasury-status-pills");
    if (statusPills) {
      statusPills.addEventListener("click", function (ev) {
        const btn = ev.target.closest("[data-status]");
        if (!btn) return;
        state.treasuryStatusFilter = btn.getAttribute("data-status");
        renderTreasuryView();
      });
    }

    const treasurySearch = $("treasury-search-input");
    if (treasurySearch) {
      treasurySearch.addEventListener("input", function () {
        state.treasurySearch = treasurySearch.value;
        renderTreasuryTable();
      });
    }

    const treasuryClear = $("btn-treasury-clear");
    if (treasuryClear) {
      treasuryClear.addEventListener("click", function () {
        state.treasuryStatusFilter = "all";
        state.treasurySearch = "";
        state.selectedCompanyName = null;
        if (treasurySearch) treasurySearch.value = "";
        renderTreasuryView();
      });
    }

    // View 3: Card selector tabs
    const cardTabs = $("embed-card-tabs");
    if (cardTabs) {
      cardTabs.addEventListener("click", function (ev) {
        const btn = ev.target.closest("[data-card]");
        if (!btn) return;
        state.activeCardId = btn.getAttribute("data-card");
        syncEmbedPreview();
      });
    }

    // View 3: Preview mode toggle (iframe vs PNG)
    const iframePreviewBtn = $("btn-preview-iframe");
    const pngPreviewBtn = $("btn-preview-png");
    if (iframePreviewBtn) {
      iframePreviewBtn.addEventListener("click", function () {
        state.previewMode = "iframe";
        syncEmbedPreview();
      });
    }
    if (pngPreviewBtn) {
      pngPreviewBtn.addEventListener("click", function () {
        state.previewMode = "png";
        syncEmbedPreview();
      });
    }

    // View 3: Snippet mode switch
    const htmlBtn = $("btn-snippet-html");
    const mdBtn = $("btn-snippet-md");
    if (htmlBtn) {
      htmlBtn.addEventListener("click", function () {
        state.snippetMode = "iframe";
        syncEmbedPreview();
      });
    }
    if (mdBtn) {
      mdBtn.addEventListener("click", function () {
        state.snippetMode = "markdown";
        syncEmbedPreview();
      });
    }

    // View 3: Copy embed actions
    const copyIframeBtn = $("btn-copy-iframe");
    if (copyIframeBtn) {
      copyIframeBtn.addEventListener("click", function () {
        state.snippetMode = "iframe";
        syncEmbedPreview();
        copyText(getActiveEmbedPayload().iframeHtml, "Copied responsive <iframe> embed HTML");
      });
    }

    const copyMdBtn = $("btn-copy-markdown");
    if (copyMdBtn) {
      copyMdBtn.addEventListener("click", function () {
        state.snippetMode = "markdown";
        syncEmbedPreview();
        copyText(getActiveEmbedPayload().markdownEmbed, "Copied Markdown publication embed");
      });
    }

    // View 3: Publishing mode toggle (X Thread vs Weekly Brief)
    const threadModeBtn = $("btn-copy-mode-thread");
    const briefModeBtn = $("btn-copy-mode-brief");
    if (threadModeBtn) {
      threadModeBtn.addEventListener("click", function () {
        state.publishMode = "thread";
        syncPublishMode();
      });
    }
    if (briefModeBtn) {
      briefModeBtn.addEventListener("click", function () {
        state.publishMode = "brief";
        syncPublishMode();
      });
    }

    const copyPubAllBtn = $("btn-copy-publish-all");
    if (copyPubAllBtn) {
      copyPubAllBtn.addEventListener("click", function () {
        if (!state.brief) return;
        if (state.publishMode === "thread") {
          const allText = (state.brief.x_thread || []).join("\n\n");
          copyText(allText, "Copied 5-post X thread");
        } else {
          copyText(state.brief.weekly_note_markdown || "", "Copied Weekly Research Brief Markdown");
        }
      });
    }

    const threadPane = $("x-thread-pane");
    if (threadPane) {
      threadPane.addEventListener("click", function (ev) {
        const btn = ev.target.closest("[data-copy-post]");
        if (!btn || !state.brief) return;
        const idx = Number(btn.getAttribute("data-copy-post"));
        const posts = state.brief.x_thread || [];
        if (posts[idx]) {
          copyText(posts[idx], "Copied Post " + (idx + 1) + " of " + posts.length);
        }
      });
    }
  }

  // ==================== BOOTSTRAP ====================
  document.addEventListener("DOMContentLoaded", function () {
    syncThemeButton();
    bindEvents();
    loadAllData(false);
  });
})();
