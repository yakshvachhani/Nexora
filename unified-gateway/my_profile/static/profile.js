// My Profile page. Follows the shell's module convention: mount() / unmount().

const OCCUPATIONS = [
  ["salaried", "Salaried"], ["self_employed", "Self-employed"], ["business", "Business owner"],
  ["student", "Student"], ["investor", "Investor"], ["educator", "Educator"],
  ["retired", "Retired"], ["other", "Other"],
];
const CHOICES = {
  knowledge_level: ["Investment experience", [
    ["beginner", "Beginner", "New to markets and learning the basics"],
    ["intermediate", "Intermediate", "Comfortable with stocks and mutual funds"],
    ["advanced", "Advanced", "Experienced with analysis and strategy"],
  ]],
  risk_preference: ["Risk tolerance", [
    ["conservative", "Conservative", "Protecting capital comes first"],
    ["moderate", "Moderate", "Balance between growth and stability"],
    ["aggressive", "Aggressive", "Accept large swings for higher growth"],
  ]],
  investment_horizon: ["Investment horizon", [
    ["short", "Short-term", "Under 1 year"],
    ["medium", "Medium-term", "1 to 5 years"],
    ["long", "Long-term", "More than 5 years"],
  ]],
};
const MARKETS = [["NSE", "NSE"], ["BSE", "BSE"], ["BOTH", "Both"]];
const SECTORS = [
  ["it", "IT"], ["banking", "Banking"], ["healthcare", "Healthcare"], ["energy", "Energy"],
  ["fmcg", "FMCG"], ["auto", "Auto"], ["pharma", "Pharma"], ["metals", "Metals"],
  ["realty", "Realty"], ["telecom", "Telecom"], ["infrastructure", "Infrastructure"], ["media", "Media"],
];
const INCOME = [
  ["below_25000", "Below ₹25,000"], ["25000_50000", "₹25,000 – ₹50,000"],
  ["50000_75000", "₹50,000 – ₹75,000"], ["75000_100000", "₹75,000 – ₹1,00,000"],
  ["above_100000", "Above ₹1,00,000"],
];
const NOTIFICATIONS = [
  ["market_movements", "Market movement alerts", "Significant moves in major indices"],
  ["watchlist_prices", "Watchlist price alerts", "Price changes in stocks you follow"],
  ["research_updates", "AI research updates", "New AI-generated research and explainers"],
  ["portfolio", "Portfolio notifications", "Activity in your virtual portfolio"],
  ["email", "Email notifications", "Receive the alerts above by email"],
];
const SECTIONS = [
  ["personal", "Personal information"], ["investment", "Investment profile"],
  ["notifications", "Notifications"], ["privacy", "Financial privacy"], ["security", "Account security"],
];
const TEXT_KEYS = ["name", "username", "city", "country"];
const NAV_CONTROLS = "[data-nav], #sm-brand-home, #sm-user-pill, #sm-core-logout, [data-search-path]";

// Unsaved edits survive re-renders (language switch, browser Back). Memory only.
let pendingDraft = null;
let view = null;

const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const clone = (value) => JSON.parse(JSON.stringify(value));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function formatDate(iso) {
  const date = iso ? new Date(iso) : null;
  return date && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })
    : "Not available";
}

function toForm(profile) {
  const form = {};
  [...TEXT_KEYS, "occupation", "knowledge_level", "risk_preference", "investment_horizon", "preferred_market", "income_range"]
    .forEach((key) => { form[key] = profile[key] || ""; });
  form.preferred_sectors = SECTORS.map(([id]) => id).filter((id) => profile.preferred_sectors.includes(id));
  form.notification_prefs = { ...profile.notification_prefs };
  return form;
}

function changedFields() {
  const out = {};
  Object.keys(view.draft).forEach((key) => {
    if (!same(view.draft[key], view.saved[key])) out[key] = view.draft[key];
  });
  return out;
}

const isDirty = () => Boolean(view?.saved) && Object.keys(changedFields()).length > 0;

function validate(form) {
  const errors = {};
  // Only fields the user changed are checked, so older stored values never block a save.
  const changed = (key) => form[key] !== view.saved[key];
  if (changed("name") && form.name.trim().length < 2) errors.name = "Enter at least 2 characters.";
  if (changed("username") && form.username && !/^[a-z0-9_]{3,30}$/i.test(form.username.trim())) {
    errors.username = "Use 3–30 letters, numbers or underscores.";
  }
  return errors;
}

/* ---------- markup ---------- */

function textField(key, label, extra = "", hint = "") {
  return `
    <div class="nxp-field">
      <label for="nxp-${key}">${label}</label>
      <input type="text" id="nxp-${key}" data-field="${key}" value="${esc(view.draft[key])}" ${extra}
             aria-describedby="nxp-${key}-error" />
      ${hint ? `<span class="nxp-hint">${hint}</span>` : ""}
      <span class="nxp-error" id="nxp-${key}-error" data-error="${key}"></span>
    </div>`;
}

function selectField(key, label, options, emptyLabel) {
  const value = view.draft[key];
  // Keep a stored value that is not in the list instead of silently replacing it.
  const all = value && !options.some(([id]) => id === value) ? [[value, value], ...options] : options;
  return `
    <div class="nxp-field">
      <label for="nxp-${key}">${label}</label>
      <select id="nxp-${key}" data-field="${key}">
        <option value="">${emptyLabel}</option>
        ${all.map(([id, text]) => `<option value="${esc(id)}" ${id === value ? "selected" : ""}>${esc(text)}</option>`).join("")}
      </select>
    </div>`;
}

function card(id, title, subtitle, body) {
  return `
    <section class="nxp-card" id="nxp-sec-${id}" aria-labelledby="nxp-h-${id}">
      <div class="nxp-card-head"><h2 id="nxp-h-${id}">${title}</h2><p class="nxp-muted">${subtitle}</p></div>
      ${body}
    </section>`;
}

function headerMarkup() {
  const { account } = view.data;
  return `
    <header class="nxp-card nxp-header">
      <div class="nxp-avatar-col">
        <div class="nxp-avatar" data-avatar></div>
        <input type="file" accept="image/jpeg,image/png,image/webp" data-avatar-input class="nxp-sr" tabindex="-1" aria-label="Choose profile photo" />
        <div class="nxp-avatar-actions">
          <button type="button" class="nxp-link" data-action="avatar-pick">Change photo</button>
          <button type="button" class="nxp-link" data-action="avatar-remove" hidden>Remove</button>
        </div>
      </div>
      <div class="nxp-identity">
        <h1 data-display-name></h1>
        <div class="nxp-email">
          <span>${esc(account.email)}</span>
          <span class="nxp-chip ${account.email_verified ? "is-good" : "is-warn"}">${account.email_verified ? "Email confirmed" : "Email not confirmed"}</span>
        </div>
        <div class="nxp-meta">
          <span class="nxp-chip">${esc(account.account_type)} account</span>
          <span class="nxp-muted">Member since ${formatDate(account.created_at)}</span>
        </div>
      </div>
      <button type="button" class="nxp-btn" data-action="edit">Edit profile</button>
    </header>`;
}

function personalMarkup() {
  return card("personal", "Personal information", "How Nexora addresses and localises your experience.", `
    <div class="nxp-grid">
      ${textField("name", "Full name", 'maxlength="80" autocomplete="name" required')}
      ${textField("username", "Username", 'maxlength="30" autocomplete="username" spellcheck="false"', "A display handle. It is not used to sign in.")}
      <div class="nxp-field">
        <label for="nxp-email">Email address</label>
        <input type="email" id="nxp-email" value="${esc(view.data.account.email)}" readonly />
        <span class="nxp-hint">Changing your sign-in email is not supported yet.</span>
      </div>
      ${selectField("occupation", "Occupation", OCCUPATIONS, "Not specified")}
      ${textField("city", "City", 'maxlength="64" autocomplete="address-level2"')}
      ${textField("country", "Country", 'maxlength="56" autocomplete="country-name"')}
    </div>`);
}

function investmentMarkup() {
  const groups = Object.entries(CHOICES).map(([key, [legend, options]]) => `
    <fieldset>
      <legend>${legend}</legend>
      <div class="nxp-options">
        ${options.map(([id, title, text]) => `
          <label class="nxp-option">
            <input type="radio" name="${key}" value="${id}" data-field="${key}" ${view.draft[key] === id ? "checked" : ""} />
            <span><strong>${title}</strong><small>${text}</small></span>
          </label>`).join("")}
      </div>
    </fieldset>`).join("");

  return card("investment", "Investment profile", "Used to personalise explanations and content. This is not investment advice.", `
    ${groups}
    <fieldset>
      <legend>Preferred market</legend>
      <div class="nxp-picks">
        ${MARKETS.map(([id, text]) => `<label class="nxp-pick"><input type="radio" name="preferred_market" value="${id}" data-field="preferred_market" ${view.draft.preferred_market === id ? "checked" : ""} /><span>${text}</span></label>`).join("")}
      </div>
    </fieldset>
    <fieldset>
      <legend>Preferred sectors <span class="nxp-muted" data-sector-count></span></legend>
      <div class="nxp-picks">
        ${SECTORS.map(([id, text]) => `<label class="nxp-pick"><input type="checkbox" value="${id}" data-sector ${view.draft.preferred_sectors.includes(id) ? "checked" : ""} /><span>${text}</span></label>`).join("")}
      </div>
    </fieldset>
    <div class="nxp-field"><label for="nxp-currency">Preferred currency</label>
      <input type="text" id="nxp-currency" value="INR (₹)" readonly />
      <span class="nxp-hint">Nexora currently supports Indian Rupees only.</span>
    </div>`);
}

function notificationsMarkup() {
  return card("notifications", "Notification preferences", "Choose what you want to hear about.", `
    <p class="nxp-note">Your choices are saved now. Alert and email delivery is not available yet, so nothing is sent today.</p>
    ${NOTIFICATIONS.map(([id, title, text]) => `
      <div class="nxp-row">
        <div><label for="nxp-n-${id}"><h3>${title}</h3></label><p class="nxp-muted">${text}</p></div>
        <input type="checkbox" role="switch" id="nxp-n-${id}" data-notify="${id}" ${view.draft.notification_prefs[id] ? "checked" : ""} />
      </div>`).join("")}`);
}

function privacyMarkup() {
  return card("privacy", "Financial privacy", "Income is optional and is never shown to other users.", `
    <div class="nxp-grid">
      ${selectField("income_range", "Monthly income range (optional)", INCOME, "Not provided")}
      <p class="nxp-muted">It can be used to tailor financial learning. Choose “Not provided” and save to delete the stored value.</p>
    </div>`);
}

function securityMarkup() {
  const { security, account } = view.data;
  const google = security.google_connected
    ? ["Connected", "is-good", "You can sign in with your Google account."]
    : security.demo_google
      ? ["Demo only", "is-warn", "Created with the demo Google picker. No real Google account is linked."]
      : ["Not connected", "", "Google is not linked to this account."];

  const password = security.can_change_password
    ? `<button type="button" class="nxp-btn" data-action="password-toggle" aria-expanded="false" aria-controls="nxp-password-form">Change password</button>`
    : `<span class="nxp-chip">No password</span>`;

  return card("security", "Account security", "Sign-in methods and sessions.", `
    <div class="nxp-row is-action">
      <div><h3>Password</h3><p class="nxp-muted">${security.can_change_password ? "Use at least 8 characters." : "This account signs in through Google, so there is no password to change here."}</p></div>
      ${password}
    </div>
    <form class="nxp-password" id="nxp-password-form" novalidate hidden>
      <input type="email" value="${esc(account.email)}" autocomplete="username" hidden />
      <div class="nxp-field"><label for="nxp-pw-current">Current password</label><input type="password" id="nxp-pw-current" autocomplete="current-password" maxlength="128" /></div>
      <div class="nxp-grid">
        <div class="nxp-field"><label for="nxp-pw-new">New password</label><input type="password" id="nxp-pw-new" autocomplete="new-password" maxlength="72" /></div>
        <div class="nxp-field"><label for="nxp-pw-confirm">Confirm new password</label><input type="password" id="nxp-pw-confirm" autocomplete="new-password" maxlength="72" /></div>
      </div>
      <span class="nxp-error" data-password-error role="alert"></span>
      <div><button type="submit" class="nxp-btn nxp-btn-primary">Update password</button></div>
    </form>
    <div class="nxp-row">
      <div><h3>Google account</h3><p class="nxp-muted">${google[2]}</p></div>
      <span class="nxp-chip ${google[1]}">${google[0]}</span>
    </div>
    <div class="nxp-row">
      <div><h3>Two-factor authentication</h3><p class="nxp-muted">Setting up two-factor authentication is not available in Nexora yet.</p></div>
      <span class="nxp-chip ${security.two_factor_enabled ? "is-good" : ""}">${security.two_factor_enabled ? "Enabled" : "Not enabled"}</span>
    </div>
    <div class="nxp-row is-action">
      <div><h3>Sessions</h3><p class="nxp-muted">Last sign-in ${formatDate(account.last_sign_in_at)}. A device list is not available, but you can sign out everywhere else.</p></div>
      <button type="button" class="nxp-btn" data-action="revoke">Sign out other devices</button>
    </div>
    <div class="nxp-row">
      <div><h3>Account created</h3></div>
      <span class="nxp-muted">${formatDate(account.created_at)}</span>
    </div>`);
}

/* ---------- rendering and state ---------- */

const $ = (selector) => view.root.querySelector(selector);

function setBusy(button, busy) {
  button.disabled = busy;
  button.classList.toggle("is-busy", busy);
}

function initials() {
  const source = view.saved.name || view.data.account.email;
  return source.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join("");
}

function paintAvatar() {
  const holder = $("[data-avatar]");
  const src = view.avatarUrl || view.data.avatar.provider_url;
  holder.textContent = "";
  if (src) {
    const img = document.createElement("img");
    img.alt = "Your profile photo";
    img.referrerPolicy = "no-referrer";
    img.onerror = () => { holder.textContent = initials(); };
    img.src = src;
    holder.append(img);
  } else {
    holder.textContent = initials();
  }
  $('[data-action="avatar-remove"]').hidden = !view.data.avatar.uploaded;
}

function refresh(message = "", isError = false) {
  const dirty = isDirty();
  const errors = validate(view.draft);
  view.root.querySelectorAll("[data-error]").forEach((el) => {
    const key = el.dataset.error;
    el.textContent = errors[key] || "";
    $(`[data-field="${key}"]`).setAttribute("aria-invalid", errors[key] ? "true" : "false");
  });
  $("[data-display-name]").textContent = view.saved.name || "Add your name";
  const count = view.draft.preferred_sectors.length;
  $("[data-sector-count]").textContent = count ? `· ${count} selected` : "";

  const status = $("[data-status]");
  status.textContent = message || (dirty ? "You have unsaved changes." : "All changes saved.");
  status.classList.toggle("is-error", isError);
  $(".nxp-savebar").classList.toggle("is-dirty", dirty);
  $('[data-action="save"]').disabled = view.saving || !dirty || Object.keys(errors).length > 0;
  $('[data-action="discard"]').disabled = view.saving || !dirty;

  pendingDraft = dirty ? { uid: view.uid, changes: clone(changedFields()) } : null;
}

function renderPage() {
  view.root.innerHTML = `
    ${headerMarkup()}
    <div class="nxp-layout">
      <nav class="nxp-tabs" aria-label="Profile sections">
        ${SECTIONS.map(([id, text]) => `<button type="button" data-section="${id}">${text}</button>`).join("")}
      </nav>
      <div class="nxp-sections">
        ${personalMarkup()}${investmentMarkup()}${notificationsMarkup()}${privacyMarkup()}${securityMarkup()}
        <div class="nxp-savebar">
          <span data-status role="status" aria-live="polite"></span>
          <div class="nxp-savebar-actions">
            <button type="button" class="nxp-btn" data-action="discard">Discard</button>
            <button type="button" class="nxp-btn nxp-btn-primary" data-action="save">Save changes</button>
          </div>
        </div>
      </div>
    </div>`;
  paintAvatar();
  refresh();
}

function renderState(html) {
  view.root.innerHTML = html;
}

async function load() {
  const current = view;
  renderState(`<div role="status"><span class="nxp-sr">Loading your profile</span><div class="nxp-skeleton"></div><div class="nxp-skeleton"></div></div>`);
  try {
    const res = await current.context.apiFetch(`${current.context.apiBase.core}/profile/details`);
    if (view !== current) return;
    current.data = res.data;
    current.saved = toForm(res.data.profile);
    current.draft = clone(current.saved);
    if (pendingDraft?.uid === current.uid) Object.assign(current.draft, clone(pendingDraft.changes));
    renderPage();
    if (res.data.avatar.uploaded) loadAvatar(current);
  } catch (err) {
    if (view !== current) return;
    const expired = err.status === 401;
    renderState(`
      <div class="nxp-card nxp-state" role="alert">
        <h2>${expired ? "Your session has expired" : "We couldn’t load your profile"}</h2>
        <p class="nxp-muted">${expired ? "Sign in again to continue." : esc(err.message)}</p>
        <button type="button" class="nxp-btn nxp-btn-primary" data-action="${expired ? "signin" : "retry"}">${expired ? "Sign in" : "Try again"}</button>
      </div>`);
  }
}

async function loadAvatar(current) {
  try {
    const res = await current.context.apiFetch(`${current.context.apiBase.core}/profile/avatar`);
    if (view !== current) return;
    current.avatarUrl = res.data.data_url;
    paintAvatar();
  } catch {
    // Initials remain visible.
  }
}

/* ---------- actions ---------- */

async function save() {
  const current = view;
  const changes = changedFields();
  if (current.saving || !Object.keys(changes).length || Object.keys(validate(current.draft)).length) return;
  current.saving = true;
  const button = $('[data-action="save"]');
  setBusy(button, true);
  refresh("Saving…");
  try {
    const res = await current.context.apiFetch(`${current.context.apiBase.core}/profile/details`, {
      method: "PUT",
      body: JSON.stringify(changes),
    });
    current.onUserUpdate(res.data.user);
    if (pendingDraft?.uid === current.uid) pendingDraft = null;
    current.context.notify("Profile saved.", "success");
    if (view !== current) return;
    const { user, ...data } = res.data;
    const stored = toForm(data.profile);
    // Keep anything the user typed while the request was in flight.
    Object.keys(stored).forEach((key) => {
      if (same(current.draft[key], key in changes ? changes[key] : current.saved[key])) current.draft[key] = clone(stored[key]);
    });
    current.data = data;
    current.saved = stored;
    current.saving = false;
    current.root.querySelectorAll("input[type=text][data-field]").forEach((el) => { el.value = current.draft[el.dataset.field]; });
    setBusy(button, false);
    paintAvatar();
    refresh();
  } catch (err) {
    current.context.notify(err.message, "error");
    if (view !== current) return;
    current.saving = false;
    setBusy(button, false);
    refresh(`Not saved: ${err.message}`, true);
  }
}

function discard() {
  view.draft = clone(view.saved);
  pendingDraft = null;
  const open = window.scrollY;
  renderPage();
  window.scrollTo(0, open);
}

// Resize in the browser so uploads stay small.
async function shrinkImage(file) {
  const bitmap = await createImageBitmap(file);
  const side = Math.min(bitmap.width, bitmap.height);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = Math.min(320, side);
  canvas.getContext("2d").drawImage(
    bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) => canvas.toBlob(
    (blob) => (blob ? resolve(blob) : reject(new Error("Could not read that image."))), "image/webp", 0.86));
}

async function uploadAvatar(file) {
  const current = view;
  if (!file) return;
  const button = $('[data-action="avatar-pick"]');
  try {
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) throw new Error("Choose a JPEG, PNG or WebP image.");
    if (file.size > 8 * 1024 * 1024) throw new Error("Choose an image smaller than 8 MB.");
    setBusy(button, true);
    const blob = await shrinkImage(file);
    await current.context.apiFetch(`${current.context.apiBase.core}/profile/avatar`, {
      method: "PUT", headers: { "Content-Type": blob.type }, body: blob,
    });
    current.context.notify("Photo updated.", "success");
    if (view !== current) return;
    current.data.avatar.uploaded = true;
    await loadAvatar(current);
  } catch (err) {
    current.context.notify(err.message, "error");
  } finally {
    setBusy(button, false);
  }
}

async function removeAvatar(button) {
  const current = view;
  setBusy(button, true);
  try {
    await current.context.apiFetch(`${current.context.apiBase.core}/profile/avatar`, { method: "DELETE" });
    current.context.notify("Photo removed.", "success");
    if (view !== current) return;
    current.data.avatar.uploaded = false;
    current.avatarUrl = null;
    paintAvatar();
  } catch (err) {
    current.context.notify(err.message, "error");
  } finally {
    setBusy(button, false);
  }
}

async function changePassword(form) {
  const current = view;
  const [oldEl, newEl, confirmEl] = ["current", "new", "confirm"].map((k) => $(`#nxp-pw-${k}`));
  const error = $("[data-password-error]");
  const problem = !oldEl.value ? "Enter your current password."
    : newEl.value.length < 8 ? "The new password needs at least 8 characters."
      : newEl.value !== confirmEl.value ? "The new passwords do not match."
        : newEl.value === oldEl.value ? "The new password must differ from the current one." : "";
  error.textContent = problem;
  if (problem) return;
  const button = form.querySelector('[type="submit"]');
  setBusy(button, true);
  try {
    await current.context.apiFetch(`${current.context.apiBase.core}/profile/password`, {
      method: "POST",
      body: JSON.stringify({ current_password: oldEl.value, new_password: newEl.value }),
    });
    form.reset();
    form.hidden = true;
    current.root.querySelector('[data-action="password-toggle"]')?.setAttribute("aria-expanded", "false");
    current.context.notify("Password changed.", "success");
  } catch (err) {
    error.textContent = err.message;
  } finally {
    setBusy(button, false);
  }
}

async function revokeOthers(button) {
  const current = view;
  if (!window.confirm("Sign out of Nexora on all your other devices?")) return;
  setBusy(button, true);
  try {
    await current.context.apiFetch(`${current.context.apiBase.core}/profile/sessions/revoke-others`, { method: "POST" });
    current.context.notify("Other devices have been signed out.", "success");
  } catch (err) {
    current.context.notify(err.message, "error");
  } finally {
    setBusy(button, false);
  }
}

/* ---------- events ---------- */

function onInput(event) {
  const el = event.target;
  if (!view.draft) return;
  if (el.dataset.field) {
    view.draft[el.dataset.field] = el.value;
  } else if (el.hasAttribute("data-sector")) {
    const picked = new Set([...view.root.querySelectorAll("[data-sector]:checked")].map((i) => i.value));
    view.draft.preferred_sectors = SECTORS.map(([id]) => id).filter((id) => picked.has(id));
  } else if (el.dataset.notify) {
    view.draft.notification_prefs[el.dataset.notify] = el.checked;
  } else {
    return;
  }
  refresh();
}

function onClick(event) {
  const section = event.target.closest("[data-section]");
  if (section) {
    view.root.querySelectorAll("[data-section]").forEach((b) => b.removeAttribute("aria-current"));
    section.setAttribute("aria-current", "true");
    $(`#nxp-sec-${section.dataset.section}`).scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const action = button.dataset.action;
  if (action === "save") save();
  else if (action === "discard") discard();
  else if (action === "retry") load();
  else if (action === "signin") { localStorage.removeItem("sm_auth_token"); window.location.assign("/login"); }
  else if (action === "edit") $("#nxp-name").focus();
  else if (action === "avatar-pick") $("[data-avatar-input]").click();
  else if (action === "avatar-remove") removeAvatar(button);
  else if (action === "revoke") revokeOthers(button);
  else if (action === "password-toggle") {
    const form = $("#nxp-password-form");
    form.hidden = !form.hidden;
    button.setAttribute("aria-expanded", String(!form.hidden));
    if (!form.hidden) $("#nxp-pw-current").focus();
  }
}

// Runs before the shell's own handlers, so leaving can be cancelled without editing them.
function guardNavigation(event) {
  const control = event.target.closest?.(NAV_CONTROLS);
  if (!control || !isDirty()) return;
  if (control.dataset.nav === "/profile" || control.id === "sm-user-pill") return;
  if (window.confirm("You have unsaved profile changes. Leave and discard them?")) {
    view.draft = clone(view.saved);
    pendingDraft = null;
  } else {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
}

function guardUnload(event) {
  if (isDirty()) {
    event.preventDefault();
    event.returnValue = "";
  }
}

function loadStyles() {
  if (document.getElementById("nxp-styles")) return Promise.resolve();
  return new Promise((resolve) => {
    const link = document.createElement("link");
    link.id = "nxp-styles";
    link.rel = "stylesheet";
    link.href = "/profile-assets/profile.css";
    link.onload = link.onerror = resolve;
    document.head.append(link);
  });
}

export async function mount(mountEl, context, { onUserUpdate = () => {} } = {}) {
  unmount();
  const root = document.createElement("div");
  root.className = "nxp";
  const current = { root, context, onUserUpdate, uid: context.user?.supabase_uid, data: null, saved: null, draft: null, avatarUrl: null, saving: false };
  view = current;
  await loadStyles();
  if (view !== current) return;
  mountEl.replaceChildren(root);

  root.addEventListener("input", onInput);
  root.addEventListener("click", onClick);
  root.addEventListener("change", (e) => {
    if (e.target.hasAttribute("data-avatar-input")) {
      uploadAvatar(e.target.files[0]);
      e.target.value = "";
    }
  });
  root.addEventListener("submit", (e) => {
    e.preventDefault();
    changePassword(e.target);
  });
  // Enter in a personal-information field saves.
  root.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.matches("input[type=text][data-field]")) save();
  });
  document.addEventListener("click", guardNavigation, true);
  window.addEventListener("beforeunload", guardUnload);
  await load();
}

export function unmount() {
  document.removeEventListener("click", guardNavigation, true);
  window.removeEventListener("beforeunload", guardUnload);
  view = null;
}
