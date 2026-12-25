/* Local SEO Audit Kit — vanilla client logic (no dependencies, safe DOM rendering) */
"use strict";

const GBP_ITEMS = [
  {
    id: "gbp_primary_category",
    group: "Categories",
    title: "Primary category is accurate",
    hint: "Matches your main service (e.g., Plumber, Hair Salon, Dental Clinic, Cafe).",
    priority: "High",
    weight: 15,
  },
  {
    id: "gbp_secondary_categories",
    group: "Categories",
    title: "Relevant secondary categories added",
    hint: "Add up to 3–4 truthful extra categories (avoid unrelated ones).",
    priority: "Medium",
    weight: 10,
  },
  {
    id: "gbp_photos_count",
    group: "Photos",
    title: "At least 10 real photos uploaded",
    hint: "Include storefront/exterior, inside view, team, and work or menu photos.",
    priority: "High",
    weight: 10,
  },
  {
    id: "gbp_photos_recent",
    group: "Photos",
    title: "Fresh photos added in the last 60 days",
    hint: "Regular genuine photos show customers your business is active.",
    priority: "Low",
    weight: 5,
  },
  {
    id: "gbp_reviews_reply",
    group: "Reviews",
    title: "Replied to all recent reviews",
    hint: "Answer politely to both positive and negative reviews.",
    priority: "High",
    weight: 15,
  },
  {
    id: "gbp_reviews_steady",
    group: "Reviews",
    title: "Honest review request habit in place",
    hint: "Ask happy customers via a direct link (no fake reviews or pre-screening).",
    priority: "Medium",
    weight: 10,
  },
  {
    id: "gbp_posts_recent",
    group: "Posts",
    title: "Posted an update, offer, or event in last 30 days",
    hint: "Short seasonal updates or offers keep the listing fresh.",
    priority: "Medium",
    weight: 5,
  },
  {
    id: "gbp_hours_accurate",
    group: "Hours",
    title: "Regular and holiday hours are up to date",
    hint: "Customers often filter by 'Open now' — confirm timings match reality.",
    priority: "High",
    weight: 10,
  },
  {
    id: "gbp_nap_consistent",
    group: "NAP Consistency",
    title: "Name, Address & Phone match your website",
    hint: "Exact same spelling, street format, and phone number on GBP and site.",
    priority: "High",
    weight: 15,
  },
  {
    id: "gbp_contact_link",
    group: "NAP Consistency",
    title: "Working website link and click-to-call number",
    hint: "Test the GBP website button and phone number on mobile.",
    priority: "Medium",
    weight: 5,
  },
];

const PRIORITY_RANK = { High: 0, Medium: 1, Low: 2 };
const STATUS_LABEL = {
  pass: "Good",
  warn: "Review",
  fail: "Fix needed",
  unknown: "Check nahi ho paya",
};

const state = {
  audit: null,
  gbpChecked: new Set(),
};

const form = document.getElementById("audit-form");
const runBtn = document.getElementById("run-audit-btn");
const statusText = document.getElementById("audit-status");
const liveAnnouncer = document.getElementById("live-announcer");
const websiteSection = document.getElementById("website-section");
const websiteMetaLine = document.getElementById("website-meta-line");
const websiteNotices = document.getElementById("website-notices");
const websiteChecksList = document.getElementById("website-checks-list");
const gbpChecklistEl = document.getElementById("gbp-checklist");
const gbpProgressLabel = document.getElementById("gbp-progress-label");
const reportSubtitle = document.getElementById("report-subtitle");
const reportBusinessBar = document.getElementById("report-business-bar");
const overallScoreEl = document.getElementById("overall-score");
const overallScoreNoteEl = document.getElementById("overall-score-note");
const websiteScoreEl = document.getElementById("website-score");
const websiteScoreNoteEl = document.getElementById("website-score-note");
const gbpScoreEl = document.getElementById("gbp-score");
const gbpScoreNoteEl = document.getElementById("gbp-score-note");
const countPassEl = document.getElementById("count-pass");
const countWarnEl = document.getElementById("count-warn");
const countFailEl = document.getElementById("count-fail");
const countUnknownEl = document.getElementById("count-unknown");
const fixListEl = document.getElementById("fix-list");
const goodListEl = document.getElementById("good-list");
const fixCountEl = document.getElementById("fix-count");
const goodCountEl = document.getElementById("good-count");
const unknownPanelEl = document.getElementById("unknown-panel");
const unknownListEl = document.getElementById("unknown-list");
const downloadBtn = document.getElementById("download-report-btn");
const printBtn = document.getElementById("print-report-btn");

/* Small DOM element builder that always uses textContent for safety */
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function announce(message) {
  liveAnnouncer.textContent = "";
  setTimeout(() => {
    liveAnnouncer.textContent = message;
  }, 50);
}

/* Keep aria-invalid and aria-describedby synced with :user-invalid */
function setupValidationSync() {
  const supportsUserInvalid = typeof CSS !== "undefined" && CSS.supports("selector(:user-invalid)");
  const dirty = new WeakSet();

  const linkError = (input, shown) => {
    const errorId = input.dataset.error;
    if (!errorId) return;
    const ids = (input.getAttribute("aria-describedby") || "")
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) input.setAttribute("aria-describedby", ids.join(" "));
    else input.removeAttribute("aria-describedby");
  };

  const syncField = (input, forceShow = false) => {
    if (!input.matches?.("input, select")) return;
    const invalid = forceShow
      ? !input.validity.valid
      : supportsUserInvalid
        ? input.matches(":user-invalid")
        : dirty.has(input) && !input.validity.valid;

    if (!supportsUserInvalid) {
      input.classList.toggle("user-invalid-fallback", invalid);
    }
    input.setAttribute("aria-invalid", invalid ? "true" : "false");
    linkError(input, invalid);
  };

  form.querySelectorAll("input, select").forEach((input) => {
    input.setAttribute("aria-invalid", "false");
  });

  form.addEventListener(
    "blur",
    (e) => {
      dirty.add(e.target);
      syncField(e.target);
    },
    true
  );
  form.addEventListener("input", (e) => syncField(e.target));
  form.addEventListener("change", (e) => {
    dirty.add(e.target);
    syncField(e.target);
  });
  form.addEventListener(
    "invalid",
    (e) => {
      dirty.add(e.target);
      syncField(e.target, true);
    },
    true
  );
}

/* Renders the grouped manual Google Business Profile checklist */
function renderGbpChecklist() {
  const groups = new Map();
  for (const item of GBP_ITEMS) {
    if (!groups.has(item.group)) groups.set(item.group, []);
    groups.get(item.group).push(item);
  }

  gbpChecklistEl.replaceChildren();
  for (const [groupName, items] of groups.entries()) {
    const box = el("div", "gbp-group");
    box.append(el("p", "gbp-group-title", groupName));

    for (const item of items) {
      const row = el("div", "gbp-item");
      const checkbox = el("input");
      checkbox.type = "checkbox";
      checkbox.id = item.id;
      checkbox.checked = state.gbpChecked.has(item.id);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) state.gbpChecked.add(item.id);
        else state.gbpChecked.delete(item.id);
        renderReport();
      });

      const label = el("label");
      label.htmlFor = item.id;
      label.append(el("strong", "", item.title));
      label.append(el("span", "badge badge-priority", ` ${item.priority}`));
      label.append(el("span", "gbp-hint", item.hint));

      row.append(checkbox, label);
      box.append(row);
    }

    gbpChecklistEl.append(box);
  }
}

/* Renders the fetched single-page website SEO check cards */
function renderWebsiteChecks() {
  if (!state.audit) {
    websiteSection.hidden = true;
    return;
  }

  const audit = state.audit;
  websiteSection.hidden = false;

  const statusNote = audit.fetch_ok
    ? `HTTP ${audit.http_status} · Checked ${audit.final_url}`
    : `Could not load ${audit.business.url}`;
  const htmlSize = audit.metrics ? ` · HTML size: ${audit.metrics.html_kb} KB` : "";
  websiteMetaLine.textContent = `${statusNote}${htmlSize}`;

  websiteNotices.replaceChildren();
  if (audit.notices?.length) {
    websiteNotices.hidden = false;
    for (const note of audit.notices) {
      websiteNotices.append(el("div", "notice", note));
    }
  } else {
    websiteNotices.hidden = true;
  }

  websiteChecksList.replaceChildren();
  for (const check of audit.checks) {
    const li = el("li", "check-item");
    const row = el("div", "check-row");
    row.append(el("span", "check-title", check.label));

    const badges = el("div", "check-badges");
    badges.append(el("span", `badge badge-${check.status}`, STATUS_LABEL[check.status] || check.status));
    badges.append(el("span", "badge badge-priority", `Priority: ${check.priority}`));
    row.append(badges);

    li.append(row);
    li.append(el("p", "check-finding", check.finding));
    if (check.status !== "pass" && check.recommendation) {
      li.append(el("p", "check-rec", `Tip: ${check.recommendation}`));
    }
    websiteChecksList.append(li);
  }
}

/* Computes transparent scores and grouped lists used by both UI and HTML export */
function buildReportData() {
  const checkedCount = state.gbpChecked.size;
  const totalGbp = GBP_ITEMS.length;
  const gbpTotalWeight = GBP_ITEMS.reduce((sum, item) => sum + item.weight, 0);
  const gbpEarned = GBP_ITEMS.reduce(
    (sum, item) => sum + (state.gbpChecked.has(item.id) ? item.weight : 0),
    0
  );
  const gbpScore = Math.round((gbpEarned / gbpTotalWeight) * 100);

  const webScore = state.audit ? state.audit.website_score : null;
  let overallScore = null;
  let overallNote = "Run website check for full score";

  if (webScore !== null) {
    overallScore = Math.round(webScore * 0.5 + gbpScore * 0.5);
    if (overallScore >= 80) overallNote = "Strong foundation";
    else if (overallScore >= 55) overallNote = "Needs some fixes";
    else overallNote = "Priority fixes needed";
  } else if (state.audit && !state.audit.fetch_ok) {
    overallNote = "Incomplete — website check nahi ho paya";
  }

  const good = [];
  const fixes = [];
  const unknown = [];
  let warnCount = 0;
  let failCount = 0;

  if (state.audit) {
    for (const check of state.audit.checks) {
      const entry = {
        source: "Website",
        title: check.label,
        status: check.status,
        priority: check.priority,
        detail: check.finding,
        action: check.recommendation,
      };
      if (check.status === "pass") good.push(entry);
      else if (check.status === "warn") {
        warnCount += 1;
        fixes.push(entry);
      } else if (check.status === "fail") {
        failCount += 1;
        fixes.push(entry);
      } else {
        unknown.push(entry);
      }
    }
  }

  for (const item of GBP_ITEMS) {
    if (state.gbpChecked.has(item.id)) {
      good.push({
        source: "GBP",
        title: item.title,
        status: "pass",
        priority: item.priority,
        detail: item.hint,
        action: "",
      });
    } else {
      failCount += 1;
      fixes.push({
        source: "GBP",
        title: item.title,
        status: "fail",
        priority: item.priority,
        detail: "Not marked complete in manual checklist yet.",
        action: item.hint,
      });
    }
  }

  fixes.sort((a, b) => {
    const pDiff = (PRIORITY_RANK[a.priority] ?? 9) - (PRIORITY_RANK[b.priority] ?? 9);
    if (pDiff !== 0) return pDiff;
    if (a.status !== b.status) return a.status === "fail" ? -1 : 1;
    return 0;
  });

  const business = state.audit?.business || {
    name: document.getElementById("business-name").value.trim() || "Not entered",
    url: document.getElementById("website-url").value.trim() || "Not entered",
    city: document.getElementById("city").value.trim() || "Not entered",
    category: document.getElementById("category").value || "Not selected",
  };

  return {
    business,
    auditedAt: state.audit?.audited_at || new Date().toLocaleString(),
    finalUrl: state.audit?.final_url || business.url,
    checkedCount,
    totalGbp,
    gbpScore,
    webScore,
    overallScore,
    overallNote,
    good,
    fixes,
    unknown,
    counts: {
      pass: good.length,
      warn: warnCount,
      fail: failCount,
      unknown: unknown.length,
    },
  };
}

function renderReportList(container, items, emptyMessage) {
  container.replaceChildren();
  if (!items.length) {
    container.append(el("li", "empty-note", emptyMessage));
    return;
  }

  for (const item of items) {
    const li = el("li", "report-item");
    const head = el("div", "report-item-head");
    head.append(el("span", "report-item-title", `${item.title}`));

    const badges = el("div", "check-badges");
    badges.append(el("span", "badge badge-priority", item.source));
    badges.append(el("span", `badge badge-${item.status}`, item.priority));
    head.append(badges);

    li.append(head);
    li.append(el("p", "report-item-detail", item.detail));
    if (item.action) {
      li.append(el("p", "report-item-detail", `Action: ${item.action}`));
    }
    container.append(li);
  }
}

/* Updates the live report section */
function renderReport() {
  const data = buildReportData();
  gbpProgressLabel.textContent = `${data.checkedCount} / ${data.totalGbp} checked`;

  overallScoreEl.textContent = data.overallScore !== null ? `${data.overallScore}/100` : "—";
  overallScoreNoteEl.textContent = data.overallNote;

  if (data.webScore !== null) {
    websiteScoreEl.textContent = `${data.webScore}/100`;
    websiteScoreNoteEl.textContent = "Measured from 1 HTML page";
  } else if (state.audit) {
    websiteScoreEl.textContent = "N/A";
    websiteScoreNoteEl.textContent = "Check nahi ho paya";
  } else {
    websiteScoreEl.textContent = "—";
    websiteScoreNoteEl.textContent = "Not checked yet";
  }

  gbpScoreEl.textContent = `${data.gbpScore}/100`;
  gbpScoreNoteEl.textContent = `${data.checkedCount} of ${data.totalGbp} checked`;

  countPassEl.textContent = String(data.counts.pass);
  countWarnEl.textContent = String(data.counts.warn);
  countFailEl.textContent = String(data.counts.fail);
  countUnknownEl.textContent = String(data.counts.unknown);

  fixCountEl.textContent = `(${data.fixes.length})`;
  goodCountEl.textContent = `(${data.good.length})`;

  if (state.audit) {
    reportSubtitle.textContent = `Report generated on ${data.auditedAt}. Equal 50/50 weight between Website SEO and GBP checklist.`;
    reportBusinessBar.hidden = false;
    reportBusinessBar.replaceChildren();
    const pairs = [
      ["Business", data.business.name],
      ["Category", data.business.category],
      ["City", data.business.city],
      ["Checked URL", data.finalUrl],
    ];
    for (const [k, v] of pairs) {
      const box = el("div", "report-meta-item");
      box.append(el("span", "", k));
      box.append(el("strong", "", v));
      reportBusinessBar.append(box);
    }
  } else {
    reportSubtitle.textContent = "Run a website check above and/or tick your Google Business Profile items to build your report.";
    reportBusinessBar.hidden = true;
  }

  renderReportList(fixListEl, data.fixes, "Nothing pending to fix — nice work.");
  renderReportList(goodListEl, data.good, "No items completed or passed yet.");

  if (data.unknown.length) {
    unknownPanelEl.hidden = false;
    renderReportList(unknownListEl, data.unknown, "");
  } else {
    unknownPanelEl.hidden = true;
  }
}

/* Generates a standalone, offline-safe, escaped HTML file for download */
function generateStandaloneHtml(data) {
  const renderRows = (items, emptyText) => {
    if (!items.length) return `<p class="empty">${escapeHtml(emptyText)}</p>`;
    return `<ul>${items
      .map(
        (item) => `
      <li>
        <div class="row-head">
          <strong>${escapeHtml(item.title)}</strong>
          <span>
            <span class="tag">${escapeHtml(item.source)}</span>
            <span class="tag tag-${escapeHtml(item.status)}">${escapeHtml(item.priority)}</span>
          </span>
        </div>
        <p>${escapeHtml(item.detail)}</p>
        ${item.action ? `<p class="action">Action: ${escapeHtml(item.action)}</p>` : ""}
      </li>`
      )
      .join("")}</ul>`;
  };

  const overallDisplay = data.overallScore !== null ? `${data.overallScore}/100` : "—";
  const websiteDisplay = data.webScore !== null ? `${data.webScore}/100` : state.audit ? "N/A (check nahi ho paya)" : "Not checked";
  const unknownBlock = data.unknown.length
    ? `<section class="panel"><h2>Could Not Verify (Check nahi ho paya)</h2>${renderRows(data.unknown, "")}</section>`
    : "";

  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local SEO Audit Report — ${escapeHtml(data.business.name)}</title>
<style>
  body { font-family: system-ui, -apple-system, Segoe UI, sans-serif; color: #1f2933; background: #f6f5f1; margin: 0; padding: 24px; line-height: 1.5; }
  .sheet { max-width: 820px; margin: 0 auto; background: #fff; border: 1px solid #e3dfd6; border-radius: 10px; padding: 28px; }
  h1 { font-family: Georgia, serif; margin: 0 0 4px; font-size: 26px; }
  h2 { font-size: 16px; margin: 0 0 10px; }
  .sub { color: #52606d; margin: 0 0 18px; font-size: 14px; }
  .meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; padding: 12px; background: #fbfaf7; border: 1px solid #e3dfd6; border-radius: 6px; margin-bottom: 16px; font-size: 13px; }
  .meta span { display: block; color: #52606d; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; }
  .scores { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 18px; }
  .tile { border: 1px solid #e3dfd6; border-radius: 6px; padding: 12px; background: #fbfaf7; }
  .tile.main { background: #e9f1ef; border-color: #c2d7d2; }
  .tile small { display: block; font-size: 11px; text-transform: uppercase; color: #52606d; font-weight: 600; }
  .tile strong { display: block; font-family: Georgia, serif; font-size: 24px; margin-top: 2px; }
  .panel { border: 1px solid #e3dfd6; border-radius: 6px; padding: 14px 16px; margin-bottom: 14px; }
  ul { list-style: none; padding: 0; margin: 0; }
  li { border-top: 1px solid #e3dfd6; padding: 8px 0; font-size: 13px; }
  li:first-child { border-top: 0; padding-top: 0; }
  .row-head { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  p { margin: 3px 0 0; color: #52606d; word-break: break-word; }
  .action { color: #1f2933; }
  .tag { display: inline-block; font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 999px; border: 1px solid #c9c3b8; color: #52606d; margin-left: 4px; }
  .tag-pass { color: #1f5e4b; background: #eaf4f0; border-color: #c2dfd4; }
  .tag-warn { color: #7a4e00; background: #fdf5e6; border-color: #ebd6a7; }
  .tag-fail { color: #943225; background: #fbece9; border-color: #ecc5bd; }
  .tag-unknown { color: #475569; background: #eef1f4; border-color: #d1d8e0; }
  .empty { font-style: italic; }
  .foot { font-size: 12px; color: #52606d; border-top: 1px solid #e3dfd6; padding-top: 12px; margin-top: 18px; }
  @media print { body { background: #fff; padding: 0; } .sheet { border: 0; padding: 0; } }
</style>
</head>
<body>
  <article class="sheet">
    <h1>Local SEO Audit Report</h1>
    <p class="sub">Generated on ${escapeHtml(data.auditedAt)} with Local SEO Audit Kit v0.1.0</p>
    <div class="meta">
      <div><span>Business</span><strong>${escapeHtml(data.business.name)}</strong></div>
      <div><span>Category</span><strong>${escapeHtml(data.business.category)}</strong></div>
      <div><span>City</span><strong>${escapeHtml(data.business.city)}</strong></div>
      <div><span>Checked URL</span><strong>${escapeHtml(data.finalUrl)}</strong></div>
    </div>
    <div class="scores">
      <div class="tile main"><small>Overall Score</small><strong>${escapeHtml(overallDisplay)}</strong><p>${escapeHtml(data.overallNote)}</p></div>
      <div class="tile"><small>Website SEO</small><strong>${escapeHtml(websiteDisplay)}</strong><p>Single-page HTML check</p></div>
      <div class="tile"><small>GBP Checklist</small><strong>${data.gbpScore}/100</strong><p>${data.checkedCount} of ${data.totalGbp} checked</p></div>
    </div>
    <section class="panel"><h2>What to Fix (Prioritized)</h2>${renderRows(data.fixes, "Nothing pending to fix.")}</section>
    <section class="panel"><h2>What Looks Good</h2>${renderRows(data.good, "No items completed or passed yet.")}</section>
    ${unknownBlock}
    <p class="foot">Honest scope: single public HTML page check (no crawling, no Google scraping, no paid APIs) plus manual GBP checklist. Does not measure live Google rankings, backlinks, field Core Web Vitals, or private GBP Insights.</p>
  </article>
</body>
</html>`;
}

function handleDownloadReport() {
  const data = buildReportData();
  const slug = data.business.name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "business";
  const htmlContent = generateStandaloneHtml(data);
  const blob = new Blob([htmlContent], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `local-seo-audit-${slug}.html`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  announce("HTML report downloaded.");
}

async function handleSubmit(event) {
  event.preventDefault();

  const urlInput = document.getElementById("website-url");
  const rawUrl = urlInput.value.trim();
  if (rawUrl && !/^https?:\/\//i.test(rawUrl) && rawUrl.includes("://")) {
    urlInput.setCustomValidity("Only http:// and https:// URLs are supported.");
  } else if (rawUrl && !rawUrl.includes(".")) {
    urlInput.setCustomValidity("Please enter a valid domain name (e.g. example.com).");
  } else {
    urlInput.setCustomValidity("");
  }

  if (!form.checkValidity()) {
    const firstInvalid = form.querySelector(":invalid");
    if (firstInvalid) firstInvalid.focus();
    statusText.textContent = "Please complete all required fields.";
    return;
  }

  const payload = {
    business_name: document.getElementById("business-name").value.trim(),
    url: rawUrl,
    city: document.getElementById("city").value.trim(),
    category: document.getElementById("category").value,
  };

  runBtn.disabled = true;
  statusText.textContent = "Checking website (one polite request)…";

  try {
    const response = await fetch("/api/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok || !result.ok) {
      statusText.textContent = result.error || "Could not run audit. Please check your inputs.";
      announce(statusText.textContent);
      return;
    }

    state.audit = result;
    renderWebsiteChecks();
    renderReport();

    if (result.fetch_ok) {
      statusText.textContent = `Audit complete. Website score: ${result.website_score}/100.`;
    } else {
      statusText.textContent = "Website check nahi ho paya — see details below.";
    }
    announce(statusText.textContent);
    websiteSection.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    statusText.textContent = `Could not reach local server: ${err.message}`;
    announce(statusText.textContent);
  } finally {
    runBtn.disabled = false;
  }
}

document.getElementById("website-url").addEventListener("input", (e) => {
  e.target.setCustomValidity("");
});

form.addEventListener("submit", handleSubmit);
downloadBtn.addEventListener("click", handleDownloadReport);
printBtn.addEventListener("click", () => window.print());

setupValidationSync();
renderGbpChecklist();
renderReport();
