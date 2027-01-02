/**
 * /calendar — Economic & Corporate Calendar with Day/Week/Month/All views,
 * country/category/importance filters, verified vs demo labels, forecasts vs actuals,
 * before/after scenarios, .ics export, reminders, related stocks & lessons.
 */
import { escapeHtml, fmtIST } from "../lib/format.js";

const CATEGORIES = [
  ["", "All Categories"],
  ["rbi", "RBI Decisions"],
  ["cpi_wpi", "CPI / WPI"],
  ["gdp", "GDP"],
  ["union_budget", "Union Budget"],
  ["us_fed", "US Federal Reserve"],
  ["employment", "Employment"],
  ["ipo", "IPO (Open/Close/List)"],
  ["results", "Company Results"],
  ["dividend", "Dividends"],
  ["split", "Splits"],
  ["bonus", "Bonuses"],
  ["holiday", "Market Holidays"],
];

export async function renderCalendarView(root, env) {
  const { api, t, navigate, notify, addListener } = env;

  const state = {
    view: "all",
    anchorDate: "2026-12-24",
    country: "",
    category: "",
    importance: "",
    q: "",
    events: [],
  };

  async function loadEvents() {
    const qs = new URLSearchParams({ view: state.view });
    if (state.view !== "all" && state.anchorDate) qs.set("anchor_date", state.anchorDate);
    if (state.country) qs.set("country", state.country);
    if (state.category) qs.set("category", state.category);
    if (state.importance) qs.set("importance", state.importance);
    if (state.q) qs.set("q", state.q);

    try {
      const res = await api.request(`/calendar?${qs.toString()}`);
      state.events = res.data?.events || [];
      paintList();
    } catch (err) {
      if (err.name === "AbortError") return;
      const listEl = root.querySelector("#sm-cal-list");
      if (listEl) listEl.innerHTML = `<div class="sm-market-error">${escapeHtml(err.message)}</div>`;
    }
  }

  function impBadge(imp) {
    if (imp === "high") return "sm-market-badge-neg";
    if (imp === "medium") return "sm-market-badge-warn";
    return "sm-market-badge-soft";
  }

  function paintList() {
    const listEl = root.querySelector("#sm-cal-list");
    if (!listEl) return;
    if (!state.events.length) {
      listEl.innerHTML = `<div class="sm-market-empty">${escapeHtml(t("empty_state"))}</div>`;
      return;
    }

    listEl.innerHTML = state.events.map((ev) => `
      <article class="sm-market-card" style="padding:16px">
        <div class="sm-market-between" style="align-items:flex-start">
          <div>
            <div class="sm-market-row" style="margin-bottom:6px">
              <span class="sm-market-badge ${impBadge(ev.importance)}">${escapeHtml(ev.importance.toUpperCase())}</span>
              <span class="sm-market-badge sm-market-badge-info">${escapeHtml(ev.country)} • ${escapeHtml(ev.category.replaceAll("_", " ").toUpperCase())}</span>
              <span class="sm-market-badge ${ev.is_date_verified ? "sm-market-badge-pos" : "sm-market-badge-demo"}">${ev.is_date_verified ? escapeHtml(t("verified_date")) : escapeHtml(t("demo_date"))}</span>
            </div>
            <h3 style="font-size:16px">${escapeHtml(ev.title)}</h3>
            <div class="sm-market-small" style="margin-top:3px">
              <strong>${escapeHtml(ev.event_date)}</strong>${ev.event_time_utc ? ` • ${escapeHtml(fmtIST(ev.event_time_utc))}` : " • All-day / Time TBD"} • Source: ${escapeHtml(ev.source_name)}
            </div>
          </div>
          <div class="sm-market-row">
            <button type="button" class="sm-market-btn sm-market-btn-sm ${ev.has_reminder ? "sm-market-btn-accent" : ""}" data-rem="${ev.id}" data-has="${ev.has_reminder ? "1" : "0"}">
              ${ev.has_reminder ? escapeHtml(t("remove_reminder")) : escapeHtml(t("set_reminder"))}
            </button>
            <a class="sm-market-btn sm-market-btn-sm" style="text-decoration:none" href="${escapeHtml(api.marketBase)}/events/${ev.id}/ics" download>${escapeHtml(t("export_ics"))}</a>
          </div>
        </div>

        <div class="sm-market-grid-3" style="margin-top:12px;background:#F6F9F7;border-radius:10px;padding:10px;font-size:12.5px">
          <div><div class="sm-market-small">Previous</div><strong class="sm-market-num">${escapeHtml(ev.previous_value || "—")}</strong></div>
          <div><div class="sm-market-small">Forecast</div><strong class="sm-market-num">${escapeHtml(ev.forecast_value || "—")}</strong></div>
          <div><div class="sm-market-small">Actual Published</div><strong class="sm-market-num">${escapeHtml(ev.actual_value || "Pending")}</strong></div>
        </div>

        ${(ev.before_scenario || ev.after_outcome) ? `
          <div class="sm-market-grid-2" style="margin-top:10px;font-size:12.5px">
            ${ev.before_scenario ? `<div><strong>${escapeHtml(t("before_scenario"))}:</strong> <span class="sm-market-muted">${escapeHtml(ev.before_scenario)}</span></div>` : ""}
            ${ev.after_outcome ? `<div><strong>${escapeHtml(t("after_outcome"))}:</strong> <span class="sm-market-muted">${escapeHtml(ev.after_outcome)}</span></div>` : ""}
          </div>` : ""}

        <div class="sm-market-row" style="margin-top:10px">
          ${(ev.related_symbols || []).map((sym) => `<button type="button" class="sm-market-btn sm-market-btn-sm" data-sym="${escapeHtml(sym)}">${escapeHtml(sym)}</button>`).join("")}
          ${ev.related_topic ? `<button type="button" class="sm-market-btn sm-market-btn-sm" data-topic="${escapeHtml(ev.related_topic)}">${escapeHtml(t("open_lesson"))}: ${escapeHtml(ev.related_topic)}</button>` : ""}
          ${ev.related_article_id ? `<button type="button" class="sm-market-btn sm-market-btn-primary sm-market-btn-sm" data-emi>EMI Calculator</button><button type="button" class="sm-market-btn sm-market-btn-sm" data-quiz="${escapeHtml(ev.related_article_id)}" data-quiz-topic="${escapeHtml(ev.related_topic || "interest_rates")}">News Quiz</button>` : ""}
        </div>
      </article>`).join("");

    listEl.querySelectorAll("[data-sym]").forEach((b) => {
      addListener(b, "click", () => {
        const s = b.dataset.sym;
        if (s.startsWith("^")) navigate(`/market-detective?symbol=${encodeURIComponent(s)}`);
        else navigate(`/stocks/${encodeURIComponent(s)}`);
      });
    });
    listEl.querySelectorAll("[data-topic]").forEach((b) => addListener(b, "click", () => navigate(`/learn/${encodeURIComponent(b.dataset.topic)}`)));
    listEl.querySelectorAll("[data-emi]").forEach((b) => addListener(b, "click", () => navigate("/calculators/emi?rate=8.5&change=0.25")));
    listEl.querySelectorAll("[data-quiz]").forEach((b) => addListener(b, "click", () => navigate(`/quiz/${encodeURIComponent(b.dataset.quizTopic || "interest_rates")}?article_id=${encodeURIComponent(b.dataset.quiz)}`)));

    listEl.querySelectorAll("[data-rem]").forEach((b) => {
      addListener(b, "click", async () => {
        const id = b.dataset.rem;
        const has = b.dataset.has === "1";
        try {
          if (has) {
            await api.request(`/events/${id}/reminder`, { method: "DELETE" });
            notify("Reminder removed", "info");
          } else {
            await api.request(`/events/${id}/reminder`, { method: "POST", body: JSON.stringify({ remind_before_minutes: 60 }) });
            notify("Reminder set (60 min before)", "success");
          }
          loadEvents();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    });
  }

  root.innerHTML = `
    <div class="sm-market-stack">
      <div class="sm-market-page-head">
        <div>
          <h1>${escapeHtml(t("calendar_title"))}</h1>
          <p class="sm-market-page-sub">${escapeHtml(t("calendar_subtitle"))}</p>
        </div>
        <div class="sm-market-pills" id="sm-cal-views">
          <button type="button" class="sm-market-pill sm-market-active" data-view="all">All</button>
          <button type="button" class="sm-market-pill" data-view="month">Month</button>
          <button type="button" class="sm-market-pill" data-view="week">Week</button>
          <button type="button" class="sm-market-pill" data-view="day">Day</button>
        </div>
      </div>

      <section class="sm-market-card">
        <div class="sm-market-filters-grid" style="margin-bottom:0">
          <div><label class="sm-market-label">Anchor Date</label><input id="sm-cal-date" type="date" class="sm-market-input" value="${state.anchorDate}" /></div>
          <div><label class="sm-market-label">Country</label><select id="sm-cal-country" class="sm-market-select"><option value="">All</option><option value="IN">India (IN)</option><option value="US">United States (US)</option><option value="JP">Japan (JP)</option></select></div>
          <div><label class="sm-market-label">Category</label><select id="sm-cal-cat" class="sm-market-select">${CATEGORIES.map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}</select></div>
          <div><label class="sm-market-label">Importance</label><select id="sm-cal-imp" class="sm-market-select"><option value="">All</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></div>
          <div><label class="sm-market-label">Search</label><input id="sm-cal-q" class="sm-market-input" placeholder="RBI, IPO, TCS..." /></div>
        </div>
      </section>

      <div id="sm-cal-list" class="sm-market-stack"><div class="sm-market-skeleton"></div></div>
    </div>
  `;

  root.querySelectorAll("[data-view]").forEach((btn) => {
    addListener(btn, "click", () => {
      state.view = btn.dataset.view;
      root.querySelectorAll("[data-view]").forEach((x) => x.classList.toggle("sm-market-active", x === btn));
      loadEvents();
    });
  });
  addListener(root.querySelector("#sm-cal-date"), "change", (e) => { state.anchorDate = e.target.value; loadEvents(); });
  addListener(root.querySelector("#sm-cal-country"), "change", (e) => { state.country = e.target.value; loadEvents(); });
  addListener(root.querySelector("#sm-cal-cat"), "change", (e) => { state.category = e.target.value; loadEvents(); });
  addListener(root.querySelector("#sm-cal-imp"), "change", (e) => { state.importance = e.target.value; loadEvents(); });
  addListener(root.querySelector("#sm-cal-q"), "input", (e) => { state.q = e.target.value; loadEvents(); });

  await loadEvents();
}
