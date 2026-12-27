/**
 * SmartMoney — Member 2 Frontend Feature Module (AI & Financial News Intelligence)
 *
 * Exports:
 *   - mount(container, context)
 *   - unmount()
 *   - mountChat(container, context, payload) -> cleanup()
 *
 * Owned routes:
 *   /news, /news/:id, /impact/:articleId, /chat, /scam-detector
 *
 * Security:
 *   - Zero AI keys in frontend code.
 *   - Zero raw HTML rendering of article/model/user text (strict DOM node creation).
 *   - Disposes AbortControllers, event listeners, and SpeechSynthesis on unmount.
 */

const BASE_PATH_URL = new URL('./', import.meta.url);

let _activeCleanup = null;
const _i18nCache = {};

/* --------------------------------------------------------------------------
 * Safe DOM Helpers & Localization
 * -------------------------------------------------------------------------- */
function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'className') {
      node.className = v;
    } else if (k === 'textContent') {
      node.textContent = String(v);
    } else if (k.startsWith('on') && typeof v === 'function') {
      node.addEventListener(k.slice(2).toLowerCase(), v);
    } else if (k === 'disabled' || k === 'checked' || k === 'selected') {
      node[k] = Boolean(v);
    } else {
      node.setAttribute(k, String(v));
    }
  }
  const list = Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child === null || child === undefined || child === false) continue;
    node.appendChild(typeof child === 'string' || typeof child === 'number'
      ? document.createTextNode(String(child))
      : child);
  }
  return node;
}

function formatINR(num) {
  const n = Number(num);
  if (!Number.isFinite(n)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: Number.isInteger(n) ? 0 : 2,
  }).format(n);
}

function formatIST(iso) {
  if (!iso) return '—';
  try {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return new Intl.DateTimeFormat('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: 'Asia/Kolkata',
    }).format(dt) + ' IST';
  } catch {
    return iso;
  }
}

async function loadDict(lang) {
  const code = ['en', 'hi', 'gu'].includes(lang) ? lang : 'en';
  if (_i18nCache[code]) return _i18nCache[code];
  try {
    const res = await fetch(new URL(`i18n/${code}.json`, BASE_PATH_URL));
    if (!res.ok) throw new Error('i18n fetch failed');
    const data = await res.json();
    _i18nCache[code] = data;
    return data;
  } catch {
    if (code !== 'en') return loadDict('en');
    return {};
  }
}

function t(dict, key, fallback = key) {
  return (dict && dict[key]) || fallback;
}

function ensureCssLoaded() {
  const id = 'sm-ai-module-css';
  if (document.getElementById(id)) return;
  const link = document.createElement('link');
  link.id = id;
  link.rel = 'stylesheet';
  link.href = new URL('module.css', BASE_PATH_URL).href;
  document.head.appendChild(link);
}

function resolveAiBase(context) {
  if (context && context.apiBase && typeof context.apiBase === 'object' && context.apiBase.ai) {
    return context.apiBase.ai.replace(/\/$/, '');
  }
  if (typeof context?.apiBase === 'string') {
    return context.apiBase.replace(/\/$/, '');
  }
  return 'http://localhost:8001/api/v1/ai';
}

async function callApi(context, path, options = {}, signal) {
  const url = `${resolveAiBase(context)}${path}`;
  if (context && typeof context.apiFetch === 'function') {
    const envelope = await context.apiFetch(url, { ...options, signal });
    return envelope && 'data' in envelope ? envelope.data : envelope;
  }
  const resp = await fetch(url, {
    ...options,
    signal,
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
  });
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok || body?.success === false) {
    const err = new Error(body?.error?.message || `HTTP ${resp.status}`);
    err.status = resp.status;
    err.code = body?.error?.code || 'REQUEST_FAILED';
    throw err;
  }
  return 'data' in body ? body.data : body;
}

function notify(context, message, type = 'info') {
  if (context && typeof context.notify === 'function') {
    context.notify(message, type);
  }
}

function navigate(context, path) {
  if (context && typeof context.navigate === 'function') {
    context.navigate(path);
  } else {
    window.history.pushState({}, '', path);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }
}

function safeSpeak(text, lang, onEnd) {
  if (!('speechSynthesis' in window)) return false;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang === 'hi' ? 'hi-IN' : (lang === 'gu' ? 'gu-IN' : 'en-IN');
  utter.onend = () => onEnd && onEnd();
  utter.onerror = () => onEnd && onEnd();
  window.speechSynthesis.speak(utter);
  return true;
}

function stopSpeak() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
}

function parseRoute() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/news';
  const newsMatch = path.match(/^\/news\/(\d+)$/);
  if (newsMatch) return { view: 'detail', articleId: Number(newsMatch[1]) };
  const impactMatch = path.match(/^\/impact\/(\d+)$/);
  if (impactMatch) return { view: 'impact', articleId: Number(impactMatch[1]) };
  if (path === '/chat') return { view: 'chat' };
  if (path === '/scam-detector') return { view: 'scam' };
  return { view: 'news' };
}

function buildHighlightedNodes(text, phrases) {
  if (!phrases || !phrases.length) return [document.createTextNode(text)];
  const escaped = phrases
    .filter(Boolean)
    .sort((a, b) => b.length - a.length)
    .map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  if (!escaped.length) return [document.createTextNode(text)];
  const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = String(text).split(regex);
  return parts.map((part) => {
    const isMatch = phrases.some((p) => p.toLowerCase() === part.toLowerCase());
    if (isMatch) {
      return el('mark', { className: 'sm-ai-highlight', textContent: part });
    }
    return document.createTextNode(part);
  });
}

function badgeClassForRelevance(rel) {
  const v = String(rel || '').toLowerCase();
  if (v === 'high') return 'sm-ai-badge sm-ai-badge-high';
  if (v === 'medium') return 'sm-ai-badge sm-ai-badge-medium';
  return 'sm-ai-badge sm-ai-badge-low';
}

/* --------------------------------------------------------------------------
 * View 1: /news (Briefing, Search, Filters, Cards, Compare 2 Articles)
 * -------------------------------------------------------------------------- */
async function renderNewsView(root, state, signal) {
  const { context, dict } = state;
  const lang = state.lang;

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: t(dict, 'module_title') }),
        el('div', { className: 'sm-ai-muted', textContent: 'From financial headlines to verified facts, personal impact, and learning.' }),
      ]),
      el('div', { className: 'sm-ai-header-actions' }, [
        el('button', {
          className: 'sm-ai-btn',
          onClick: () => navigate(context, '/chat'),
          textContent: t(dict, 'ask_smartmoney'),
        }),
        el('button', {
          className: 'sm-ai-btn',
          onClick: () => navigate(context, '/scam-detector'),
          textContent: t(dict, 'scam_title'),
        }),
      ]),
    ]),
    el('div', { className: 'sm-ai-skeleton' }),
  );

  let dashboard;
  let categories = [];
  let feed;
  try {
    [dashboard, categories, feed] = await Promise.all([
      callApi(context, `/dashboard?language=${lang}`, {}, signal),
      callApi(context, '/categories', {}, signal).catch(() => []),
      callApi(context, `/news?page=1&page_size=24&language=${lang}&sort=trending`, {}, signal),
    ]);
  } catch (err) {
    if (err.name === 'AbortError') return;
    root.replaceChildren(
      el('div', { className: 'sm-ai-error' }, [
        el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'error_generic') }),
        el('p', { className: 'sm-ai-muted', textContent: err.message }),
      ]),
    );
    return;
  }

  const filterState = {
    search: '',
    category: '',
    topic: '',
    sort: 'trending',
    compareIds: [],
  };

  const briefingBox = el('section', { className: 'sm-ai-briefing' }, [
    el('div', { className: 'sm-ai-meta-row' }, [
      el('span', { className: 'sm-ai-badge sm-ai-badge-lime', textContent: t(dict, 'daily_briefing') }),
      dashboard?.briefing?.is_demo
        ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') })
        : null,
    ]),
    el('div', { className: 'sm-ai-spacer' }),
    el('h2', { className: 'sm-ai-h2', textContent: dashboard?.briefing?.headline || t(dict, 'daily_briefing') }),
    el('p', { textContent: dashboard?.briefing?.summary || '' }),
    el(
      'ul',
      { className: 'sm-ai-briefing-list' },
      (dashboard?.briefing?.highlights || []).map((h) => el('li', { textContent: h })),
    ),
  ]);

  const compareSlot = el('div');
  const gridSlot = el('div', { className: 'sm-ai-grid-3' });

  const searchInput = el('input', {
    className: 'sm-ai-input',
    type: 'search',
    placeholder: t(dict, 'search_placeholder'),
  });
  const catSelect = el('select', { className: 'sm-ai-select' }, [
    el('option', { value: '', textContent: t(dict, 'all_categories') }),
    ...categories.map((c) =>
      el('option', {
        value: c.slug,
        textContent: lang === 'hi' ? c.name_hi : (lang === 'gu' ? c.name_gu : c.name_en),
      }),
    ),
  ]);
  const topicSelect = el('select', { className: 'sm-ai-select' }, [
    el('option', { value: '', textContent: t(dict, 'all_topics') }),
    ...[
      'interest_rates', 'inflation', 'banking', 'stock_market', 'mutual_funds',
      'currency', 'commodities', 'taxation', 'personal_finance', 'financial_safety',
      'ipo', 'retirement', 'global_economy',
    ].map((tp) => el('option', { value: tp, textContent: tp.replace(/_/g, ' ') })),
  ]);
  const sortSelect = el('select', { className: 'sm-ai-select' }, [
    el('option', { value: 'trending', textContent: t(dict, 'sort_trending') }),
    el('option', { value: 'latest', textContent: t(dict, 'sort_latest') }),
  ]);

  let currentItems = feed?.items || [];

  function renderComparePanel() {
    if (filterState.compareIds.length === 0) {
      compareSlot.replaceChildren();
      return;
    }
    const chosen = filterState.compareIds
      .map((id) => currentItems.find((a) => a.id === id))
      .filter(Boolean);

    compareSlot.replaceChildren(
      el('div', { className: 'sm-ai-card', style: 'margin-bottom: 16px; border-color: #13765E;' }, [
        el('div', { className: 'sm-ai-header', style: 'margin-bottom: 10px;' }, [
          el('h3', { className: 'sm-ai-h3', textContent: `${t(dict, 'compare_articles')} (${chosen.length}/2)` }),
          el('button', {
            className: 'sm-ai-btn',
            textContent: 'Clear',
            onClick: () => {
              filterState.compareIds = [];
              renderComparePanel();
              renderCards();
            },
          }),
        ]),
        el('div', { className: 'sm-ai-grid-2' }, chosen.map((art) =>
          el('div', { className: 'sm-ai-kpi' }, [
            el('div', { className: 'sm-ai-meta-row' }, [
              el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: art.primary_topic.replace(/_/g, ' ') }),
              art.is_demo ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') }) : null,
            ]),
            el('h4', { style: 'margin: 8px 0 4px; font-size: 0.95rem;', textContent: art.title }),
            el('div', { className: 'sm-ai-small', textContent: `${art.source?.name || 'Source'} • ${formatIST(art.published_at)}` }),
            el('p', { className: 'sm-ai-muted', style: 'margin: 8px 0 0;', textContent: art.excerpt }),
          ]),
        )),
      ]),
    );
  }

  function renderCards() {
    if (!currentItems.length) {
      gridSlot.replaceChildren(
        el('div', { className: 'sm-ai-empty', style: 'grid-column: 1 / -1;' }, [
          el('p', { className: 'sm-ai-muted', textContent: t(dict, 'empty_news') }),
        ]),
      );
      return;
    }

    gridSlot.replaceChildren(
      ...currentItems.map((art) => {
        const isCompared = filterState.compareIds.includes(art.id);
        return el('article', { className: 'sm-ai-card sm-ai-card-hover sm-ai-news-card' }, [
          el('div', { className: 'sm-ai-meta-row' }, [
            art.is_demo ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') }) : null,
            el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: art.primary_topic.replace(/_/g, ' ') }),
            el('span', { className: 'sm-ai-small', textContent: `${art.reading_time_minutes} ${t(dict, 'reading_time')}` }),
          ]),
          el('h3', { className: 'sm-ai-h3', textContent: art.title }),
          el('p', { className: 'sm-ai-muted', style: 'margin: 0;', textContent: art.excerpt }),
          el('div', { className: 'sm-ai-small', textContent: `${art.source?.name || t(dict, 'source_label')} • ${formatIST(art.published_at)}` }),
          el('div', { className: 'sm-ai-card-actions' }, [
            el('button', {
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: t(dict, 'read_explainer'),
              onClick: () => navigate(context, `/news/${art.id}`),
            }),
            el('button', {
              className: 'sm-ai-btn',
              textContent: t(dict, 'my_impact'),
              onClick: () => navigate(context, `/impact/${art.id}`),
            }),
            el('button', {
              className: `sm-ai-btn ${isCompared ? 'sm-ai-btn-active' : ''}`,
              textContent: isCompared ? 'Selected' : 'Compare',
              onClick: () => {
                if (filterState.compareIds.includes(art.id)) {
                  filterState.compareIds = filterState.compareIds.filter((x) => x !== art.id);
                } else if (filterState.compareIds.length < 2) {
                  filterState.compareIds.push(art.id);
                } else {
                  filterState.compareIds = [filterState.compareIds[1], art.id];
                }
                renderComparePanel();
                renderCards();
              },
            }),
            el('button', {
              className: 'sm-ai-btn',
              textContent: art.is_bookmarked ? t(dict, 'bookmarked') : t(dict, 'bookmark'),
              onClick: async (e) => {
                try {
                  await callApi(context, '/bookmarks', {
                    method: 'POST',
                    body: JSON.stringify({ article_id: art.id }),
                  });
                  art.is_bookmarked = true;
                  e.currentTarget.textContent = t(dict, 'bookmarked');
                  notify(context, 'Article bookmarked.', 'success');
                } catch (err) {
                  notify(context, err.message || 'Sign in required to bookmark.', 'error');
                }
              },
            }),
          ]),
        ]);
      }),
    );
  }

  async function reloadList() {
    const params = new URLSearchParams({
      page: '1',
      page_size: '24',
      language: lang,
      sort: filterState.sort,
    });
    if (filterState.search) params.set('search', filterState.search);
    if (filterState.category) params.set('category', filterState.category);
    if (filterState.topic) params.set('topic', filterState.topic);
    try {
      const next = await callApi(context, `/news?${params.toString()}`, {}, signal);
      currentItems = next?.items || [];
      renderCards();
    } catch (err) {
      if (err.name !== 'AbortError') notify(context, err.message, 'error');
    }
  }

  let debounceTimer = null;
  searchInput.addEventListener('input', () => {
    filterState.search = searchInput.value.trim();
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(reloadList, 250);
  });
  catSelect.addEventListener('change', () => { filterState.category = catSelect.value; reloadList(); });
  topicSelect.addEventListener('change', () => { filterState.topic = topicSelect.value; reloadList(); });
  sortSelect.addEventListener('change', () => { filterState.sort = sortSelect.value; reloadList(); });

  renderCards();

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: t(dict, 'module_title') }),
        el('div', { className: 'sm-ai-muted', textContent: 'Article 123 demo scenario ready in English, Hindi, and Gujarati.' }),
      ]),
      el('div', { className: 'sm-ai-header-actions' }, [
        el('button', {
          className: 'sm-ai-btn sm-ai-btn-primary',
          textContent: 'Open Article #123',
          onClick: () => navigate(context, '/news/123'),
        }),
        el('button', { className: 'sm-ai-btn', textContent: t(dict, 'chat_title'), onClick: () => navigate(context, '/chat') }),
        el('button', { className: 'sm-ai-btn', textContent: t(dict, 'scam_title'), onClick: () => navigate(context, '/scam-detector') }),
      ]),
    ]),
    briefingBox,
    el('div', { className: 'sm-ai-toolbar' }, [searchInput, catSelect, topicSelect, sortSelect]),
    compareSlot,
    gridSlot,
  );

  return () => clearTimeout(debounceTimer);
}

/* --------------------------------------------------------------------------
 * View 2: /news/:id (Structured Explainer, 4 Difficulty Modes, Fact Split)
 * -------------------------------------------------------------------------- */
async function renderDetailView(root, state, articleId, signal) {
  const { context, dict } = state;
  const lang = state.lang;
  let difficulty = 'beginner';
  let speaking = false;

  root.replaceChildren(el('div', { className: 'sm-ai-skeleton' }));

  let article;
  let related;
  try {
    [article, related] = await Promise.all([
      callApi(context, `/news/${articleId}?language=${lang}`, {}, signal),
      callApi(context, `/news/${articleId}/related?language=${lang}`, {}, signal).catch(() => ({
        same_event_coverage: [],
        related_topic_articles: [],
      })),
    ]);
  } catch (err) {
    if (err.name === 'AbortError') return;
    root.replaceChildren(
      el('div', { className: 'sm-ai-error' }, [
        el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'error_generic') }),
        el('p', { textContent: err.message }),
        el('button', { className: 'sm-ai-btn', textContent: t(dict, 'back_to_news'), onClick: () => navigate(context, '/news') }),
      ]),
    );
    return;
  }

  const explContainer = el('div');

  async function loadExplanation() {
    explContainer.replaceChildren(el('div', { className: 'sm-ai-skeleton' }));
    try {
      const res = await callApi(
        context,
        `/news/${articleId}/explanation?language=${lang}&difficulty=${difficulty}`,
        {},
        signal,
      );
      const ex = res.explanation || {};

      const listenBtn = el('button', {
        className: 'sm-ai-btn',
        textContent: speaking ? t(dict, 'stop_audio') : t(dict, 'listen'),
        onClick: () => {
          if (speaking) {
            stopSpeak();
            speaking = false;
            listenBtn.textContent = t(dict, 'listen');
          } else {
            const speechText = `${article.title}. ${ex.what_happened || ''} ${ex.why_it_matters || ''}`;
            speaking = safeSpeak(speechText, lang, () => {
              speaking = false;
              listenBtn.textContent = t(dict, 'listen');
            });
            if (speaking) listenBtn.textContent = t(dict, 'stop_audio');
          }
        },
      });

      explContainer.replaceChildren(
        el('div', { className: 'sm-ai-meta-row', style: 'margin-bottom: 12px;' }, [
          el('span', { className: 'sm-ai-badge sm-ai-badge-info', textContent: `Provider: ${res.provider}` }),
          res.is_fallback
            ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'template_badge') })
            : null,
          listenBtn,
        ]),
        el('div', { className: 'sm-ai-grid-3' }, [
          el('div', { className: 'sm-ai-fact-box' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'reported_facts') }),
            el('ul', { className: 'sm-ai-list' }, (ex.reported_facts || []).map((f) => el('li', { textContent: f }))),
          ]),
          el('div', { className: 'sm-ai-interp-box' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'interpretations') }),
            el('ul', { className: 'sm-ai-list' }, (ex.interpretations || []).map((f) => el('li', { textContent: f }))),
          ]),
          el('div', { className: 'sm-ai-hypo-box' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'hypothetical_scenarios') }),
            el('ul', { className: 'sm-ai-list' }, (ex.hypothetical_scenarios || []).map((f) => el('li', { textContent: f }))),
          ]),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('div', { className: 'sm-ai-grid-2' }, [
          el('div', { className: 'sm-ai-card' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'what_happened') }),
            el('p', { className: 'sm-ai-muted', textContent: ex.what_happened || '' }),
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'why_it_happened'), style: 'margin-top: 12px;' }),
            el('p', { className: 'sm-ai-muted', textContent: ex.why_it_happened || '' }),
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'why_it_matters'), style: 'margin-top: 12px;' }),
            el('p', { className: 'sm-ai-muted', textContent: ex.why_it_matters || '' }),
          ]),
          el('div', { className: 'sm-ai-card' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'key_numbers') }),
            el('div', { className: 'sm-ai-grid-2', style: 'margin-top: 8px;' }, (ex.key_numbers || []).map((n) =>
              el('div', { className: 'sm-ai-kpi' }, [
                el('div', { className: 'sm-ai-kpi-label', textContent: n.label || '' }),
                el('div', { className: 'sm-ai-kpi-val', textContent: n.value || '' }),
              ]),
            )),
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'key_terms'), style: 'margin-top: 14px;' }),
            el('ul', { className: 'sm-ai-list' }, (ex.key_terms || []).map((d) =>
              el('li', {}, [
                el('strong', { textContent: `${d.term}: ` }),
                document.createTextNode(d.definition || ''),
              ]),
            )),
          ]),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('div', { className: 'sm-ai-grid-2' }, [
          el('div', { className: 'sm-ai-card' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'beneficiaries') }),
            el('ul', { className: 'sm-ai-list' }, (ex.potential_beneficiaries || []).map((x) => el('li', { textContent: x }))),
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'affected_groups'), style: 'margin-top: 12px;' }),
            el('ul', { className: 'sm-ai-list' }, (ex.affected_groups || []).map((x) => el('li', { textContent: x }))),
          ]),
          el('div', { className: 'sm-ai-card' }, [
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'near_term') }),
            el('p', { className: 'sm-ai-muted', textContent: ex.near_term_effects || '' }),
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'longer_term'), style: 'margin-top: 10px;' }),
            el('p', { className: 'sm-ai-muted', textContent: ex.longer_term_effects || '' }),
            el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'historical_context'), style: 'margin-top: 10px;' }),
            el('p', { className: 'sm-ai-muted', textContent: ex.historical_context || '' }),
          ]),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('div', { className: 'sm-ai-card' }, [
          el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'uncertainties') }),
          el('ul', { className: 'sm-ai-list' }, (ex.uncertainties || []).map((x) => el('li', { textContent: x }))),
          ex.follow_up_questions?.length
            ? el('div', { style: 'margin-top: 14px;' }, [
                el('div', { className: 'sm-ai-small', textContent: 'Suggested Follow-Up Questions:' }),
                el('div', { className: 'sm-ai-meta-row', style: 'margin-top: 6px;' }, ex.follow_up_questions.map((q) =>
                  el('button', {
                    className: 'sm-ai-btn',
                    textContent: q,
                    onClick: () => {
                      if (context?.openChat) context.openChat({ type: 'article', id: article.id, prompt: q });
                      else navigate(context, '/chat');
                    },
                  }),
                )),
              ])
            : null,
        ]),
      );
    } catch (err) {
      if (err.name === 'AbortError') return;
      explContainer.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  const diffButtons = [
    ['beginner', t(dict, 'difficulty_beginner')],
    ['intermediate', t(dict, 'difficulty_intermediate')],
    ['advanced', t(dict, 'difficulty_advanced')],
    ['eli15', t(dict, 'difficulty_eli15')],
  ];
  const btnNodes = [];
  const diffBar = el('div', { className: 'sm-ai-header-actions', style: 'margin: 16px 0;' }, diffButtons.map(([mode, label]) => {
    const b = el('button', {
      className: `sm-ai-btn ${mode === difficulty ? 'sm-ai-btn-active' : ''}`,
      textContent: label,
      onClick: () => {
        difficulty = mode;
        btnNodes.forEach((item) => {
          item.btn.className = `sm-ai-btn ${item.mode === difficulty ? 'sm-ai-btn-active' : ''}`;
        });
        loadExplanation();
      },
    });
    btnNodes.push({ mode, btn: b });
    return b;
  }));

  const relatedItems = [...(related?.same_event_coverage || []), ...(related?.related_topic_articles || [])];

  root.replaceChildren(
    el('button', { className: 'sm-ai-btn', textContent: `← ${t(dict, 'back_to_news')}`, onClick: () => navigate(context, '/news') }),
    el('div', { className: 'sm-ai-spacer' }),
    el('article', { className: 'sm-ai-card' }, [
      el('div', { className: 'sm-ai-meta-row' }, [
        article.is_demo ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') }) : null,
        el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: article.primary_topic.replace(/_/g, ' ') }),
        el('span', { className: 'sm-ai-small', textContent: `${article.source?.name || 'Source'} • ${formatIST(article.published_at)}` }),
      ]),
      el('h1', { className: 'sm-ai-h1', style: 'margin: 10px 0;', textContent: article.title }),
      el('p', { className: 'sm-ai-muted', textContent: article.excerpt }),
      el('div', { className: 'sm-ai-small', style: 'margin-top: 8px;' }, [
        document.createTextNode(`${t(dict, 'source_label')}: `),
        el('a', {
          className: 'sm-ai-link',
          href: article.canonical_url,
          target: '_blank',
          rel: 'noopener noreferrer',
          textContent: article.canonical_url,
        }),
      ]),
      el('div', { className: 'sm-ai-header-actions', style: 'margin-top: 14px;' }, [
        el('button', {
          className: 'sm-ai-btn sm-ai-btn-primary',
          textContent: t(dict, 'my_impact'),
          onClick: () => navigate(context, `/impact/${article.id}`),
        }),
        el('button', {
          className: 'sm-ai-btn',
          textContent: t(dict, 'ask_smartmoney'),
          onClick: () => {
            if (context?.openChat) context.openChat({ type: 'article', id: article.id });
            else navigate(context, '/chat');
          },
        }),
        el('button', {
          className: 'sm-ai-btn',
          textContent: t(dict, 'learn_topic'),
          onClick: () => navigate(context, article.recommended_links?.learn || `/learn/${article.primary_topic}`),
        }),
        el('button', {
          className: 'sm-ai-btn',
          textContent: t(dict, 'take_quiz'),
          onClick: () => navigate(context, article.recommended_links?.quiz || `/quiz/${article.primary_topic}?article_id=${article.id}`),
        }),
        el('button', {
          className: 'sm-ai-btn',
          textContent: t(dict, 'share'),
          onClick: () => {
            navigator.clipboard?.writeText(window.location.href).catch(() => {});
            notify(context, 'Article link copied.', 'success');
          },
        }),
      ]),
    ]),
    diffBar,
    explContainer,
    relatedItems.length
      ? el('section', { style: 'margin-top: 24px;' }, [
          el('h2', { className: 'sm-ai-h2', textContent: t(dict, 'related_coverage'), style: 'margin-bottom: 12px;' }),
          el('div', { className: 'sm-ai-grid-3' }, relatedItems.slice(0, 3).map((r) =>
            el('div', { className: 'sm-ai-card sm-ai-card-hover' }, [
              el('h3', { className: 'sm-ai-h3', textContent: r.title }),
              el('div', { className: 'sm-ai-small', style: 'margin: 6px 0;', textContent: `${r.source?.name || 'Source'} • ${formatIST(r.published_at)}` }),
              el('button', { className: 'sm-ai-btn', textContent: t(dict, 'read_explainer'), onClick: () => navigate(context, `/news/${r.id}`) }),
            ]),
          )),
        ])
      : null,
  );

  await loadExplanation();
  return () => stopSpeak();
}

/* --------------------------------------------------------------------------
 * View 3: /impact/:articleId (Perspectives, Member 4 Calc, Surat Impact)
 * -------------------------------------------------------------------------- */
async function renderImpactView(root, state, articleId, signal) {
  const { context, dict } = state;
  const lang = state.lang;
  let perspective = 'profile';
  let personalization = true;

  root.replaceChildren(el('div', { className: 'sm-ai-skeleton' }));

  const calcResultSlot = el('div');
  const impactSlot = el('div');

  async function runCalc(calcType, payload) {
    calcResultSlot.replaceChildren(el('div', { className: 'sm-ai-small', textContent: 'Calling Member 4 calculation API...' }));
    try {
      const res = await callApi(context, '/impact/calculate', {
        method: 'POST',
        body: JSON.stringify({ calc_type: calcType, payload }),
      }, signal);
      if (!res?.result) {
        calcResultSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: res?.note || 'Calculator service unavailable.' }));
        return;
      }
      const r = res.result;
      const badge = res.is_mock
        ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: 'Dev Fixture (Member 4 offline)' })
        : el('span', { className: 'sm-ai-badge sm-ai-badge-low', textContent: 'Live Member 4 API' });

      if (calcType === 'expense-impact') {
        calcResultSlot.replaceChildren(
          el('div', { style: 'margin-top: 12px;' }, [
            badge,
            el('div', { className: 'sm-ai-kpi-grid' }, [
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'Original / month' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.previous_expense) })]),
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'Revised / month' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.new_expense) })]),
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'Monthly Change' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.monthly_difference) })]),
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'Annual Change' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.annual_difference) })]),
            ]),
            res.note ? el('p', { className: 'sm-ai-small', textContent: res.note }) : null,
          ]),
        );
      } else {
        calcResultSlot.replaceChildren(
          el('div', { style: 'margin-top: 12px;' }, [
            badge,
            el('div', { className: 'sm-ai-kpi-grid' }, [
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'EMI at 8.50%' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.previous_emi) })]),
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'EMI at 8.75%' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.new_emi) })]),
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'Monthly Diff' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.monthly_difference) })]),
              el('div', { className: 'sm-ai-kpi' }, [el('div', { className: 'sm-ai-kpi-label', textContent: 'Annual Diff' }), el('div', { className: 'sm-ai-kpi-val', textContent: formatINR(r.annual_difference) })]),
            ]),
            res.note ? el('p', { className: 'sm-ai-small', textContent: res.note }) : null,
          ]),
        );
      }
    } catch (err) {
      if (err.name !== 'AbortError') calcResultSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  async function loadImpact() {
    impactSlot.replaceChildren(el('div', { className: 'sm-ai-skeleton' }));
    try {
      const data = await callApi(
        context,
        `/news/${articleId}/impact?language=${lang}&perspective=${perspective}&personalization=${personalization}`,
        {},
        signal,
      );

      impactSlot.replaceChildren(
        el('div', { className: 'sm-ai-card' }, [
          el('div', { className: 'sm-ai-meta-row' }, [
            el('span', { className: badgeClassForRelevance(data.relevance_label), textContent: `Relevance: ${data.relevance_label}` }),
            data.is_demo ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') }) : null,
            el('span', { className: 'sm-ai-badge sm-ai-badge-info', textContent: `Mode: ${data.personalization_mode}` }),
          ]),
          data.policy_vs_lender_note
            ? el('p', { className: 'sm-ai-muted', style: 'margin-top: 10px;', textContent: data.policy_vs_lender_note })
            : null,
          data.matched_factors?.length
            ? el('div', { className: 'sm-ai-small', style: 'margin-top: 8px;', textContent: `Matched preferences: ${data.matched_factors.join(' • ')}` })
            : null,
          el('div', { className: 'sm-ai-grid-3', style: 'margin-top: 14px;' }, Object.entries(data.effects_breakdown || {}).map(([k, v]) =>
            el('div', { className: 'sm-ai-kpi' }, [
              el('div', { className: 'sm-ai-kpi-label', textContent: k.replace(/_/g, ' ').toUpperCase() }),
              el('div', { className: 'sm-ai-small', style: 'margin-top: 6px; color: #152F2D;', textContent: String(v) }),
            ]),
          )),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('div', { className: 'sm-ai-card' }, [
          el('h2', { className: 'sm-ai-h2', textContent: t(dict, 'perspectives_title') }),
          el('p', { className: 'sm-ai-small', textContent: t(dict, 'perspectives_note') }),
          el('div', { className: 'sm-ai-grid-3', style: 'margin-top: 12px;' }, (data.perspectives || []).map((p) =>
            el('div', {
              className: 'sm-ai-card sm-ai-card-hover',
              style: perspective === p.id ? 'border-color: #103D36; background: #E4F2EA;' : '',
            }, [
              el('div', { className: 'sm-ai-meta-row' }, [
                el('span', { className: badgeClassForRelevance(p.relevance), textContent: p.relevance }),
                el('h3', { className: 'sm-ai-h3', textContent: p.role_label }),
              ]),
              el('p', { className: 'sm-ai-small', style: 'margin: 8px 0 4px;', textContent: p.policy_vs_lender }),
              el('p', { className: 'sm-ai-muted', style: 'margin: 0 0 10px;', textContent: p.direct_effect }),
              el('div', { className: 'sm-ai-header-actions' }, [
                el('button', {
                  className: 'sm-ai-btn',
                  textContent: perspective === p.id ? 'Active' : 'Preview Perspective',
                  onClick: () => {
                    perspective = p.id;
                    loadImpact();
                  },
                }),
                el('button', {
                  className: 'sm-ai-btn',
                  textContent: t(dict, 'open_calculator'),
                  onClick: () => navigate(context, p.calculator_link),
                }),
              ]),
            ]),
          )),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('div', { className: 'sm-ai-card' }, [
          el('h2', { className: 'sm-ai-h2', textContent: t(dict, 'calculator_title') }),
          el('p', { className: 'sm-ai-muted', textContent: 'Calls Member 4 shared calculation contracts (never duplicates formulas).' }),
          el('div', { className: 'sm-ai-header-actions', style: 'margin-top: 8px;' }, [
            el('button', {
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: 'EMI: ₹5L / 60m (8.50% → 8.75%)',
              onClick: () => runCalc('emi', { principal: 500000, annual_rate: 8.5, months: 60, rate_change: 0.25 }),
            }),
            ...[5, 10, 15].map((pct) =>
              el('button', {
                className: 'sm-ai-btn',
                textContent: `Petrol ₹4,000 (+${pct}%)`,
                onClick: () => runCalc('expense-impact', { monthly_expense: 4000, percentage_change: pct }),
              }),
            ),
            el('button', {
              className: 'sm-ai-btn',
              textContent: 'Full Simulator',
              onClick: () => navigate(context, data.suggested_calculator?.route || '/calculators/emi?rate=8.5&change=0.25'),
            }),
          ]),
          calcResultSlot,
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('div', { className: 'sm-ai-card' }, [
          el('h2', { className: 'sm-ai-h2', textContent: t(dict, 'surat_impact_title') }),
          el('p', { className: 'sm-ai-small', textContent: data.local_economy?.evidence_caution || '' }),
          (data.local_economy?.sectors || []).length
            ? el('div', { className: 'sm-ai-table-wrap', style: 'margin-top: 10px;' }, [
                el('table', { className: 'sm-ai-table' }, [
                  el('thead', {}, el('tr', {}, [
                    el('th', { textContent: 'Sector' }),
                    el('th', { textContent: 'Relevance' }),
                    el('th', { textContent: 'Evidence-Aware Note' }),
                  ])),
                  el('tbody', {}, data.local_economy.sectors.map((s) =>
                    el('tr', {}, [
                      el('td', { textContent: s.sector }),
                      el('td', {}, el('span', { className: badgeClassForRelevance(s.relevance), textContent: s.relevance })),
                      el('td', { textContent: s.note }),
                    ]),
                  )),
                ]),
              ])
            : el('p', { className: 'sm-ai-muted', textContent: 'No direct Surat sector evidence attached to this story.' }),
        ]),
      );
    } catch (err) {
      if (err.name !== 'AbortError') impactSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: `${t(dict, 'my_impact')} — Article #${articleId}` }),
        el('div', { className: 'sm-ai-muted', textContent: 'News-to-Wallet impact across roles, calculators, and local economy.' }),
      ]),
      el('div', { className: 'sm-ai-header-actions' }, [
        el('button', { className: 'sm-ai-btn', textContent: '← Explainer', onClick: () => navigate(context, `/news/${articleId}`) }),
        el('label', { className: 'sm-ai-btn' }, [
          el('input', {
            type: 'checkbox',
            checked: personalization,
            onChange: (e) => {
              personalization = e.target.checked;
              perspective = 'profile';
              loadImpact();
            },
          }),
          document.createTextNode(' Personalization'),
        ]),
      ]),
    ]),
    impactSlot,
  );

  await loadImpact();
}

/* --------------------------------------------------------------------------
 * Chat Component (Shared between Full-Page /chat and Floating mountChat)
 * -------------------------------------------------------------------------- */
function createChatWidget(container, context, dict, lang, payload = {}, compact = false) {
  let sessionId = null;
  let saveHistory = true;
  let lastQuestion = '';
  const controller = new AbortController();

  const messagesBox = el('div', { className: 'sm-ai-chat-messages' });
  const input = el('input', {
    className: 'sm-ai-input',
    type: 'text',
    placeholder: t(dict, 'chat_placeholder'),
    value: payload?.prompt || '',
  });
  const sendBtn = el('button', { className: 'sm-ai-btn sm-ai-btn-primary', type: 'submit', textContent: t(dict, 'chat_send') });

  function appendMessage(role, content, extra = {}) {
    const bubble = el('div', { className: `sm-ai-msg ${role === 'user' ? 'sm-ai-msg-user' : 'sm-ai-msg-assistant'}` }, [
      document.createTextNode(content),
    ]);
    if (role === 'assistant') {
      if (extra.sources?.length) {
        bubble.appendChild(el('div', { className: 'sm-ai-small', style: 'margin-top: 8px; border-top: 1px solid #DFE8E2; padding-top: 6px;' }, [
          el('strong', { textContent: 'Sources: ' }),
          ...extra.sources.map((s, idx) =>
            el('span', {}, [
              idx > 0 ? document.createTextNode(' • ') : null,
              document.createTextNode(s.title || s.url || 'Source'),
            ]),
          ),
        ]));
      }
      bubble.appendChild(el('div', { className: 'sm-ai-meta-row', style: 'margin-top: 8px;' }, [
        el('button', {
          className: 'sm-ai-btn',
          style: 'padding: 4px 8px; font-size: 0.72rem;',
          textContent: t(dict, 'chat_copy'),
          onClick: () => {
            navigator.clipboard?.writeText(content).catch(() => {});
            notify(context, 'Copied.', 'success');
          },
        }),
        el('button', {
          className: 'sm-ai-btn',
          style: 'padding: 4px 8px; font-size: 0.72rem;',
          textContent: t(dict, 'chat_save_answer'),
          onClick: async () => {
            try {
              await callApi(context, '/chat/saved', {
                method: 'POST',
                body: JSON.stringify({
                  message_id: extra.message_id || null,
                  question: extra.question || lastQuestion || 'SmartMoney Chat',
                  answer: content,
                  sources: extra.sources || [],
                  language: lang,
                }),
              });
              notify(context, 'Answer saved.', 'success');
            } catch (err) {
              notify(context, err.message, 'error');
            }
          },
        }),
        el('button', {
          className: 'sm-ai-btn',
          style: 'padding: 4px 8px; font-size: 0.72rem;',
          textContent: t(dict, 'listen'),
          onClick: () => safeSpeak(content, lang),
        }),
      ]));
    }
    messagesBox.appendChild(bubble);
    messagesBox.scrollTop = messagesBox.scrollHeight;
  }

  async function submitMessage(text) {
    const clean = text.trim();
    if (!clean) return;
    lastQuestion = clean;
    input.value = '';
    appendMessage('user', clean);
    sendBtn.disabled = true;
    const typing = el('div', { className: 'sm-ai-msg sm-ai-msg-assistant', textContent: 'Thinking...' });
    messagesBox.appendChild(typing);
    messagesBox.scrollTop = messagesBox.scrollHeight;
    try {
      const res = await callApi(context, '/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: clean,
          session_id: sessionId,
          language: lang,
          context_type: payload?.type || null,
          context_id: payload?.id !== undefined ? String(payload.id) : null,
          save_history: saveHistory,
        }),
      }, controller.signal);
      typing.remove();
      if (res.session_id) sessionId = res.session_id;
      appendMessage('assistant', res.answer, {
        sources: res.sources || [],
        message_id: res.message_id,
        question: clean,
      });
    } catch (err) {
      typing.remove();
      if (err.name !== 'AbortError') {
        appendMessage('assistant', `Error: ${err.message}`);
      }
    } finally {
      sendBtn.disabled = false;
    }
  }

  const form = el('form', {
    className: 'sm-ai-chat-form',
    onSubmit: (e) => {
      e.preventDefault();
      submitMessage(input.value);
    },
  }, [input, sendBtn]);

  const historyToggle = el('label', { className: 'sm-ai-small', style: 'display: flex; align-items: center; gap: 6px; padding: 6px 12px; background: #fff; border-top: 1px solid #DFE8E2;' }, [
    el('input', {
      type: 'checkbox',
      checked: saveHistory,
      onChange: (e) => { saveHistory = e.target.checked; },
    }),
    document.createTextNode(t(dict, 'chat_save_history')),
  ]);

  const panel = el('div', { className: `sm-ai-chat-panel ${compact ? 'sm-ai-chat-panel-compact' : ''}` }, [
    el('div', { className: 'sm-ai-chat-head' }, [
      el('div', {}, [
        el('strong', { textContent: t(dict, 'chat_title') }),
        payload?.id
          ? el('div', { style: 'font-size: 0.72rem; opacity: 0.85;', textContent: `Context: ${payload.type || 'article'} #${payload.id}` })
          : null,
      ]),
      el('button', {
        className: 'sm-ai-btn',
        style: 'padding: 4px 10px; font-size: 0.75rem;',
        textContent: t(dict, 'chat_new'),
        onClick: () => {
          sessionId = null;
          messagesBox.replaceChildren();
        },
      }),
    ]),
    messagesBox,
    historyToggle,
    form,
  ]);

  appendMessage(
    'assistant',
    payload?.id
      ? `Ask me anything about ${payload.type || 'article'} #${payload.id}. I distinguish verified facts from opinions and never invent stock quotes.`
      : 'Welcome to Ask SmartMoney! Ask about interest rates, inflation, banking, SIPs, IPOs, taxes, or Article 123.',
  );

  if (payload?.prompt) submitMessage(payload.prompt);

  if (compact) {
    container.replaceChildren(panel);
    return () => {
      controller.abort();
      stopSpeak();
    };
  }

  // Full page with suggested questions & history sidebar
  const historyList = el('div', { style: 'display: grid; gap: 8px; margin-top: 10px;' });
  async function loadHistory() {
    try {
      const sessions = await callApi(context, '/chat/history', {}, controller.signal);
      historyList.replaceChildren(
        ...(sessions.length
          ? sessions.map((s) =>
              el('div', { className: 'sm-ai-kpi', style: 'display:flex; justify-content:space-between; gap:6px; align-items:center;' }, [
                el('button', {
                  className: 'sm-ai-btn',
                  style: 'flex:1; justify-content:flex-start; text-align:left; font-size:0.78rem;',
                  textContent: s.title,
                  onClick: async () => {
                    try {
                      const detail = await callApi(context, `/chat/sessions/${s.id}`, {}, controller.signal);
                      sessionId = detail.id;
                      messagesBox.replaceChildren();
                      (detail.messages || []).forEach((m) => appendMessage(m.role, m.content, { sources: m.sources, message_id: m.id }));
                    } catch (err) {
                      notify(context, err.message, 'error');
                    }
                  },
                }),
                el('button', {
                  className: 'sm-ai-btn',
                  style: 'padding: 6px 8px; color: #DC2626;',
                  textContent: '×',
                  title: 'Delete thread',
                  onClick: async () => {
                    try {
                      await callApi(context, `/chat/sessions/${s.id}`, { method: 'DELETE' });
                      if (sessionId === s.id) { sessionId = null; messagesBox.replaceChildren(); }
                      loadHistory();
                    } catch (err) {
                      notify(context, err.message, 'error');
                    }
                  },
                }),
              ]),
            )
          : [el('div', { className: 'sm-ai-small', textContent: 'No saved threads yet.' })]),
      );
    } catch {
      historyList.replaceChildren(el('div', { className: 'sm-ai-small', textContent: 'Sign in to view history.' }));
    }
  }
  loadHistory();

  const suggested = [
    'Explain Article 123 repo rate hike in simple terms.',
    'What is the difference between a policy rate hike and my bank EMI?',
    'How does a ₹4,000 petrol bill change if fuel rises 10%?',
    'Tell me about RELIANCE.NS',
  ];

  container.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: t(dict, 'chat_title') }),
        el('div', { className: 'sm-ai-muted', textContent: t(dict, 'chat_subtitle') }),
      ]),
      el('button', { className: 'sm-ai-btn', textContent: `← ${t(dict, 'back_to_news')}`, onClick: () => navigate(context, '/news') }),
    ]),
    el('div', { className: 'sm-ai-chat-layout' }, [
      el('aside', { className: 'sm-ai-card' }, [
        el('h3', { className: 'sm-ai-h3', textContent: 'Suggested Questions' }),
        el('div', { style: 'display:grid; gap:6px; margin-top:10px;' }, suggested.map((q) =>
          el('button', {
            className: 'sm-ai-btn',
            style: 'justify-content:flex-start; text-align:left; font-size:0.8rem;',
            textContent: q,
            onClick: () => submitMessage(q),
          }),
        )),
        el('h3', { className: 'sm-ai-h3', textContent: t(dict, 'chat_history'), style: 'margin-top:20px;' }),
        historyList,
      ]),
      panel,
    ]),
  );

  return () => {
    controller.abort();
    stopSpeak();
  };
}

/* --------------------------------------------------------------------------
 * View 4: /scam-detector
 * -------------------------------------------------------------------------- */
function renderScamView(root, state, signal) {
  const { context, dict } = state;
  const lang = state.lang;

  const textarea = el('textarea', {
    className: 'sm-ai-textarea',
    rows: '5',
    placeholder: t(dict, 'scam_placeholder'),
  });
  const channelSelect = el('select', { className: 'sm-ai-select' }, [
    ['whatsapp', 'WhatsApp'],
    ['sms', 'SMS'],
    ['email', 'Email'],
    ['social_group', 'Telegram / VIP Group'],
    ['loan_offer', 'Loan Offer'],
    ['ipo_offer', 'IPO Offer'],
    ['url_text', 'Suspicious Link Text'],
  ].map(([val, label]) => el('option', { value: val, textContent: label })));

  const aiToggle = el('input', { type: 'checkbox' });
  const resultSlot = el('div', { style: 'margin-top: 20px;' });

  async function runCheck() {
    const text = textarea.value.trim();
    if (text.length < 3) {
      notify(context, 'Enter a message to analyze.', 'error');
      return;
    }
    resultSlot.replaceChildren(el('div', { className: 'sm-ai-skeleton' }));
    try {
      const res = await callApi(context, '/scam/check', {
        method: 'POST',
        body: JSON.stringify({
          text,
          channel: channelSelect.value,
          language: lang,
          use_ai_explanation: aiToggle.checked,
        }),
      }, signal);

      const sevBadgeClass = res.severity === 'high'
        ? 'sm-ai-badge sm-ai-badge-high'
        : res.severity === 'medium'
          ? 'sm-ai-badge sm-ai-badge-medium'
          : 'sm-ai-badge sm-ai-badge-low';

      const previewEl = el('div', { className: 'sm-ai-pre-preview' });
      buildHighlightedNodes(res.redacted_preview || '', res.highlighted_phrases || []).forEach((n) => previewEl.appendChild(n));

      resultSlot.replaceChildren(
        el('div', { className: 'sm-ai-card' }, [
          el('div', { className: 'sm-ai-meta-row' }, [
            el('span', { className: sevBadgeClass, textContent: `Severity: ${res.severity} (${res.risk_score}/100)` }),
            res.is_benign_warning
              ? el('span', { className: 'sm-ai-badge sm-ai-badge-info', textContent: 'Benign safety reminder detected' })
              : null,
            res.redactions_applied?.length
              ? el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: `Redacted: ${res.redactions_applied.join(', ')}` })
              : null,
          ]),
          el('p', { style: 'margin: 12px 0; font-weight: 600;', textContent: res.summary }),
          el('div', { className: 'sm-ai-small', style: 'margin-bottom: 6px;', textContent: 'Redacted Analysis Preview (sensitive values stripped, URLs NOT opened):' }),
          previewEl,
          res.matches?.length
            ? el('div', { style: 'margin-top: 14px; display: grid; gap: 10px;' }, res.matches.map((m) =>
                el('div', { className: 'sm-ai-kpi' }, [
                  el('div', { className: 'sm-ai-meta-row' }, [
                    el('span', { className: badgeClassForRelevance(m.severity), textContent: m.severity.toUpperCase() }),
                    el('strong', { textContent: m.title }),
                  ]),
                  el('p', { className: 'sm-ai-muted', style: 'margin: 6px 0 0;', textContent: m.explanation }),
                ]),
              ))
            : null,
          res.ai_explanation
            ? el('div', { className: 'sm-ai-interp-box', style: 'margin-top: 14px;' }, [
                el('strong', { textContent: `Additional Explanation (${res.ai_provider}): ` }),
                document.createTextNode(res.ai_explanation),
              ])
            : null,
          el('h3', { className: 'sm-ai-h3', textContent: 'Recommended Safety Steps', style: 'margin-top: 16px;' }),
          el('ul', { className: 'sm-ai-list' }, (res.next_steps || []).map((s) => el('li', { textContent: s }))),
          el('h3', { className: 'sm-ai-h3', textContent: 'Official Reporting Links', style: 'margin-top: 16px;' }),
          el('ul', { className: 'sm-ai-list' }, (res.official_reporting_links || []).map((l) =>
            el('li', {}, [
              el('a', { className: 'sm-ai-link', href: l.url, target: '_blank', rel: 'noopener noreferrer', textContent: l.name }),
              document.createTextNode(` — ${l.note}`),
            ]),
          )),
          el('p', { className: 'sm-ai-small', style: 'margin-top: 12px;', textContent: res.important_notice }),
        ]),
      );
    } catch (err) {
      if (err.name !== 'AbortError') resultSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  const presets = [
    ['Test Suspicious Promise', 'URGENT! Join our VIP Telegram group for SEBI approved tips. Guaranteed 10x profit, double your money! Share OTP 482910 and click bit.ly/claim-now'],
    ['Test Benign Warning', 'Safety Reminder: Banks and RBI never ask you to share your OTP, PIN, or CVV over SMS or phone calls.'],
    ['Test Neutral Text', 'The next quarterly budget meeting is scheduled for Friday at 4 PM to review household savings.'],
  ];

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: t(dict, 'scam_title') }),
        el('div', { className: 'sm-ai-muted', textContent: t(dict, 'scam_subtitle') }),
      ]),
      el('button', { className: 'sm-ai-btn', textContent: `← ${t(dict, 'back_to_news')}`, onClick: () => navigate(context, '/news') }),
    ]),
    el('div', { className: 'sm-ai-card' }, [
      el('div', { className: 'sm-ai-header-actions', style: 'margin-bottom: 12px;' }, presets.map(([label, sample]) =>
        el('button', {
          className: 'sm-ai-btn',
          textContent: label,
          onClick: () => { textarea.value = sample; runCheck(); },
        }),
      )),
      el('div', { className: 'sm-ai-grid-2', style: 'margin-bottom: 12px;' }, [
        el('div', {}, [
          el('label', { className: 'sm-ai-small', textContent: 'Message Channel' }),
          channelSelect,
        ]),
        el('div', { style: 'display:flex; align-items:flex-end;' }, [
          el('label', { className: 'sm-ai-btn', style: 'width:100%; justify-content:flex-start;' }, [
            aiToggle,
            document.createTextNode(' Optional redacted AI explanation'),
          ]),
        ]),
      ]),
      textarea,
      el('div', { className: 'sm-ai-header', style: 'margin: 12px 0 0;' }, [
        el('span', { className: 'sm-ai-small', textContent: t(dict, 'scam_privacy_note') }),
        el('button', { className: 'sm-ai-btn sm-ai-btn-primary', textContent: t(dict, 'scam_check_btn'), onClick: runCheck }),
      ]),
    ]),
    resultSlot,
  );
}

/* --------------------------------------------------------------------------
 * Public Module Exports (Required SmartMoney Contract)
 * -------------------------------------------------------------------------- */
export async function mount(container, context = {}) {
  unmount();
  ensureCssLoaded();

  const controller = new AbortController();
  let viewCleanup = null;
  const root = el('div', { className: 'sm-ai-root' });
  container.replaceChildren(root);

  const state = {
    context,
    lang: context.language || 'en',
    dict: await loadDict(context.language || 'en'),
  };

  async function render() {
    if (typeof viewCleanup === 'function') {
      viewCleanup();
      viewCleanup = null;
    }
    const route = parseRoute();
    if (route.view === 'detail') {
      viewCleanup = await renderDetailView(root, state, route.articleId, controller.signal);
    } else if (route.view === 'impact') {
      viewCleanup = await renderImpactView(root, state, route.articleId, controller.signal);
    } else if (route.view === 'chat') {
      viewCleanup = createChatWidget(root, context, state.dict, state.lang, {}, false);
    } else if (route.view === 'scam') {
      renderScamView(root, state, controller.signal);
    } else {
      viewCleanup = await renderNewsView(root, state, controller.signal);
    }
  }

  let unsubLang = null;
  if (context && typeof context.onLanguageChange === 'function') {
    unsubLang = context.onLanguageChange(async (nextLang) => {
      state.lang = nextLang;
      state.dict = await loadDict(nextLang);
      render();
    });
  }

  _activeCleanup = () => {
    controller.abort();
    stopSpeak();
    if (typeof viewCleanup === 'function') viewCleanup();
    if (typeof unsubLang === 'function') unsubLang();
    container.replaceChildren();
  };

  await render();
}

export function unmount() {
  if (typeof _activeCleanup === 'function') {
    _activeCleanup();
    _activeCleanup = null;
  }
}

export function mountChat(container, context = {}, payload = {}) {
  ensureCssLoaded();
  let cleanup = null;
  let activeLang = context.language || 'en';
  let disposed = false;

  const wrapper = el('div', { className: 'sm-ai-root', style: 'padding: 0; max-width: 100%;' });
  container.replaceChildren(wrapper);

  loadDict(activeLang).then((dict) => {
    if (disposed) return;
    cleanup = createChatWidget(wrapper, context, dict, activeLang, payload, true);
  });

  let unsub = null;
  if (context && typeof context.onLanguageChange === 'function') {
    unsub = context.onLanguageChange(async (nextLang) => {
      if (disposed) return;
      activeLang = nextLang;
      if (cleanup) cleanup();
      const dict = await loadDict(nextLang);
      cleanup = createChatWidget(wrapper, context, dict, activeLang, payload, true);
    });
  }

  return () => {
    disposed = true;
    stopSpeak();
    if (cleanup) cleanup();
    if (typeof unsub === 'function') unsub();
    container.replaceChildren();
  };
}
