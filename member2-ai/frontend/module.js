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

function getSelectedArticleId() {
  try {
    const raw = sessionStorage.getItem('sm_selected_article_id');
    const num = Number(raw);
    return Number.isInteger(num) && num > 0 ? num : null;
  } catch {
    return null;
  }
}

function setSelectedArticleId(id) {
  try {
    if (Number.isInteger(Number(id)) && Number(id) > 0) {
      sessionStorage.setItem('sm_selected_article_id', String(Number(id)));
    } else {
      sessionStorage.removeItem('sm_selected_article_id');
    }
  } catch {
    /* ignore storage errors */
  }
}

function getSelectedLiveArticle() {
  try {
    const raw = sessionStorage.getItem('sm_selected_live_article');
    if (!raw) return null;
    const obj = JSON.parse(raw);
    return obj && obj.title ? obj : null;
  } catch {
    return null;
  }
}

function setSelectedLiveArticle(art) {
  try {
    if (art && art.title) {
      sessionStorage.setItem('sm_selected_live_article', JSON.stringify({
        id: art.id,
        title: art.title,
        excerpt: art.excerpt || '',
        source_name: art.source?.name || art.source_name || 'Live Source',
        topic: art.primary_topic || art.topic || 'stock_market',
        sentiment: art.sentiment || 'neutral',
        canonical_url: art.canonical_url || '',
        published_at: art.published_at || '',
      }));
      sessionStorage.removeItem('sm_selected_article_id');
    } else {
      sessionStorage.removeItem('sm_selected_live_article');
    }
  } catch {
    /* ignore storage errors */
  }
}

function clearSelectedArticles() {
  try {
    sessionStorage.removeItem('sm_selected_article_id');
    sessionStorage.removeItem('sm_selected_live_article');
  } catch {
    /* ignore */
  }
}

function parseRoute() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/news';
  const newsMatch = path.match(/^\/news\/(\d+)$/);
  if (newsMatch) return { view: 'detail', articleId: Number(newsMatch[1]) };
  const impactMatch = path.match(/^\/impact\/(\d+)$/);
  if (impactMatch) return { view: 'impact', articleId: Number(impactMatch[1]) };
  if (path === '/impact') {
    const dbId = getSelectedArticleId();
    if (dbId) return { view: 'impact', articleId: dbId };
    const liveArt = getSelectedLiveArticle();
    if (liveArt) return { view: 'impact_live', liveArticle: liveArt };
    return { view: 'impact', articleId: null };
  }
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
 * View 1: /news (Live Real-Time RSS Newsroom + Demo Scenarios + Compare)
 * -------------------------------------------------------------------------- */
function openLiveExplainModal(context, dict, lang, art, signal) {
  const backdrop = el('div', { className: 'sm-ai-modal-backdrop' });
  const bodySlot = el('div', {}, [el('div', { className: 'sm-ai-skeleton' })]);

  function closeModal() {
    window.removeEventListener('keydown', onEsc);
    backdrop.remove();
  }
  function onEsc(e) {
    if (e.key === 'Escape') closeModal();
  }
  backdrop.addEventListener('click', (e) => {
    if (e.target === backdrop) closeModal();
  });
  window.addEventListener('keydown', onEsc);

  const modal = el('div', { className: 'sm-ai-modal' }, [
    el('div', { className: 'sm-ai-header', style: 'margin-bottom: 12px;' }, [
      el('div', {}, [
        el('div', { className: 'sm-ai-meta-row', style: 'margin-bottom: 6px;' }, [
          el('span', {
            className: `sm-ai-badge ${art.source?.trust_tier === 'official' ? 'sm-ai-badge-official' : 'sm-ai-badge-live'}`,
            textContent: art.source?.trust_tier === 'official' ? 'OFFICIAL RBI' : 'LIVE NEWS',
          }),
          el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: String(art.primary_topic || '').replace(/_/g, ' ') }),
          el('span', { className: 'sm-ai-small', textContent: `${art.source?.name || 'Source'} • ${formatIST(art.published_at)}` }),
        ]),
        el('h2', { className: 'sm-ai-h2', textContent: art.title }),
      ]),
      el('button', {
        className: 'sm-ai-btn',
        textContent: '× Close',
        onClick: closeModal,
      }),
    ]),
    bodySlot,
    el('div', { className: 'sm-ai-header-actions', style: 'margin-top: 16px; border-top: 1px solid #DFE8E2; padding-top: 12px;' }, [
      el('a', {
        className: 'sm-ai-btn sm-ai-btn-primary',
        href: art.canonical_url,
        target: '_blank',
        rel: 'noopener noreferrer',
        textContent: 'Read Original Source ↗',
        style: 'text-decoration: none;',
      }),
      el('button', {
        className: 'sm-ai-btn',
        textContent: t(dict, 'ask_smartmoney'),
        onClick: () => {
          closeModal();
          const prompt = `Explain this news headline simply: "${art.title}"`;
          if (context?.openChat) context.openChat({ type: 'general', id: null, prompt });
          else navigate(context, '/chat');
        },
      }),
    ]),
  ]);

  backdrop.appendChild(modal);
  document.body.appendChild(backdrop);

  callApi(context, '/news/live/explain', {
    method: 'POST',
    body: JSON.stringify({
      title: art.title,
      excerpt: art.excerpt || '',
      source_name: art.source?.name || 'Live Source',
      topic: art.primary_topic || 'stock_market',
      sentiment: art.sentiment || 'neutral',
      canonical_url: art.canonical_url,
      language: lang,
    }),
  }, signal)
    .then((res) => {
      const ex = res?.explanation || {};
      bodySlot.replaceChildren(
        el('div', { className: 'sm-ai-meta-row', style: 'margin-bottom: 12px;' }, [
          el('span', { className: 'sm-ai-provider-pill', textContent: `Provider: ${res?.is_fallback ? 'Free Live Explainer' : res?.provider}` }),
        ]),
        ex.ai_narrative
          ? el('div', { className: 'sm-ai-card', style: 'margin-bottom: 12px; background: #F5FBF8;' }, [
              el('h3', { className: 'sm-ai-h3', textContent: 'AI Summary' }),
              el('p', { className: 'sm-ai-muted', style: 'white-space: pre-wrap; margin: 6px 0 0;', textContent: ex.ai_narrative }),
            ])
          : null,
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
          el('div', { className: 'sm-ai-kpi' }, [
            el('div', { className: 'sm-ai-kpi-label', textContent: t(dict, 'key_numbers') }),
            el('div', { style: 'display: grid; gap: 6px; margin-top: 8px;' }, (ex.key_numbers || []).map((n) =>
              el('div', { className: 'sm-ai-small' }, [
                el('strong', { textContent: `${n.label}: ` }),
                document.createTextNode(n.value || ''),
              ]),
            )),
          ]),
          el('div', { className: 'sm-ai-kpi' }, [
            el('div', { className: 'sm-ai-kpi-label', textContent: t(dict, 'key_terms') }),
            el('ul', { className: 'sm-ai-list', style: 'margin-top: 6px;' }, (ex.key_terms || []).map((d) =>
              el('li', { className: 'sm-ai-small' }, [
                el('strong', { textContent: `${d.term}: ` }),
                document.createTextNode(d.definition || ''),
              ]),
            )),
          ]),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('ul', { className: 'sm-ai-list' }, (ex.uncertainties || []).map((u) => el('li', { className: 'sm-ai-small', textContent: u }))),
      );
    })
    .catch((err) => {
      if (err.name === 'AbortError') return;
      bodySlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    });
}

function sentimentBadge(sentiment) {
  const s = String(sentiment || 'neutral').toLowerCase();
  if (s === 'positive') return el('span', { className: 'sm-ai-badge sm-ai-badge-pos', textContent: 'Positive' });
  if (s === 'caution') return el('span', { className: 'sm-ai-badge sm-ai-badge-caution', textContent: 'Caution' });
  return el('span', { className: 'sm-ai-badge sm-ai-badge-neutral', textContent: 'Neutral' });
}

async function renderNewsView(root, state, signal) {
  const { context, dict } = state;
  const lang = state.lang;

  const filterState = {
    tab: 'live', // 'live' | 'markets' | 'official' | 'personal_finance' | 'demo'
    search: '',
    topic: '',
    sort: 'trending',
    compareIds: [],
  };

  let liveItems = [];
  let demoItems = [];
  let liveMeta = { fetched_at: null, feeds_ok: 0, feeds_total: 0, is_live: false };

  const liveStatusText = el('span', { className: 'sm-ai-small', textContent: 'Connecting to live Indian financial feeds...' });
  const refreshBtn = el('button', {
    className: 'sm-ai-btn',
    textContent: '↻ Refresh Live News',
    onClick: () => fetchLive(true),
  });

  const briefingSlot = el('div');
  const compareSlot = el('div');
  const gridSlot = el('div', { className: 'sm-ai-grid-3' }, [
    el('div', { className: 'sm-ai-skeleton' }),
    el('div', { className: 'sm-ai-skeleton' }),
    el('div', { className: 'sm-ai-skeleton' }),
  ]);

  const searchInput = el('input', {
    className: 'sm-ai-input',
    type: 'search',
    placeholder: t(dict, 'search_placeholder'),
  });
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

  const tabDefs = [
    ['live', '● All Live News'],
    ['markets', 'Markets'],
    ['official', 'RBI Official'],
    ['personal_finance', 'Personal Finance'],
    ['demo', 'Saved News'],
  ];
  const tabBtns = [];
  const tabsBar = el('div', { className: 'sm-ai-tabs' }, tabDefs.map(([key, label]) => {
    const b = el('button', {
      className: `sm-ai-tab ${key === filterState.tab ? 'is-active' : ''}`,
      textContent: label,
      onClick: () => {
        filterState.tab = key;
        tabBtns.forEach((tb) => {
          tb.btn.className = `sm-ai-tab ${tb.key === filterState.tab ? 'is-active' : ''}`;
        });
        if (key === 'demo' && demoItems.length === 0) fetchDemo();
        renderCards();
      },
    });
    tabBtns.push({ key, btn: b });
    return b;
  }));

  function renderBriefing(liveList, dashboardData) {
    const liveHighlights = (liveList || []).slice(0, 3).map((it) => `${it.title} — ${it.source?.name || 'Live'}`);
    const fallbackHighlights = dashboardData?.briefing?.highlights || [];
    const highlights = liveHighlights.length ? liveHighlights : fallbackHighlights;
    if (!highlights.length) {
      briefingSlot.replaceChildren();
      return;
    }
    briefingSlot.replaceChildren(
      el('section', { className: 'sm-ai-briefing' }, [
        el('div', { className: 'sm-ai-meta-row' }, [
          el('span', { className: 'sm-ai-badge sm-ai-badge-lime', textContent: t(dict, 'daily_briefing') }),
          liveHighlights.length
            ? el('span', { className: 'sm-ai-badge sm-ai-badge-live', textContent: `LIVE • ${liveMeta.feeds_ok}/${liveMeta.feeds_total} feeds` })
            : el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') }),
        ]),
        el('div', { className: 'sm-ai-spacer' }),
        el('h2', {
          className: 'sm-ai-h2',
          textContent: liveHighlights.length
            ? 'Today’s Real-Time Indian Financial Snapshot'
            : (dashboardData?.briefing?.headline || t(dict, 'daily_briefing')),
        }),
        el('p', {
          textContent: liveHighlights.length
            ? 'Aggregated live from Economic Times, Livemint, RBI official press releases, and Google News India (free RSS, zero paywall).'
            : (dashboardData?.briefing?.summary || ''),
        }),
        el('ul', { className: 'sm-ai-briefing-list' }, highlights.slice(0, 4).map((h) => el('li', { textContent: h }))),
      ]),
    );
  }

  function renderComparePanel() {
    if (filterState.compareIds.length === 0) {
      compareSlot.replaceChildren();
      return;
    }
    const pool = [...liveItems, ...demoItems];
    const chosen = filterState.compareIds.map((id) => pool.find((a) => String(a.id) === String(id))).filter(Boolean);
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
              el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: String(art.primary_topic || '').replace(/_/g, ' ') }),
              art.is_demo
                ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') })
                : el('span', { className: 'sm-ai-badge sm-ai-badge-live', textContent: 'LIVE' }),
            ]),
            el('h4', { style: 'margin: 8px 0 4px; font-size: 0.95rem;', textContent: art.title }),
            el('div', { className: 'sm-ai-small', textContent: `${art.source?.name || 'Source'} • ${formatIST(art.published_at)}` }),
            el('p', { className: 'sm-ai-muted', style: 'margin: 8px 0 0;', textContent: art.excerpt }),
          ]),
        )),
      ]),
    );
  }

  function filteredItems() {
    let sourceList = [];
    if (filterState.tab === 'demo') {
      sourceList = [...demoItems];
    } else {
      sourceList = [...liveItems];
      if (filterState.tab === 'markets') sourceList = sourceList.filter((i) => i.category_slug === 'markets');
      if (filterState.tab === 'official') sourceList = sourceList.filter((i) => i.source?.trust_tier === 'official');
      if (filterState.tab === 'personal_finance') sourceList = sourceList.filter((i) => i.category_slug === 'personal_finance');
    }

    if (filterState.topic) {
      sourceList = sourceList.filter((i) => i.primary_topic === filterState.topic);
    }
    if (filterState.search) {
      const q = filterState.search.toLowerCase();
      sourceList = sourceList.filter((i) =>
        String(i.title || '').toLowerCase().includes(q)
        || String(i.excerpt || '').toLowerCase().includes(q)
        || String(i.source?.name || '').toLowerCase().includes(q)
        || String(i.primary_topic || '').replace(/_/g, ' ').includes(q),
      );
    }
    if (filterState.sort === 'latest') {
      sourceList.sort((a, b) => new Date(b.published_at || 0) - new Date(a.published_at || 0));
    }
    return sourceList;
  }

  function renderCards() {
    const items = filteredItems();
    if (!items.length) {
      gridSlot.replaceChildren(
        el('div', { className: 'sm-ai-empty', style: 'grid-column: 1 / -1;' }, [
          el('p', { className: 'sm-ai-muted', textContent: filterState.tab === 'demo' && demoItems.length === 0 ? 'Loading demo scenarios...' : t(dict, 'empty_news') }),
          el('button', {
            className: 'sm-ai-btn',
            textContent: 'Reset Filters',
            onClick: () => {
              filterState.search = '';
              filterState.topic = '';
              searchInput.value = '';
              topicSelect.value = '';
              renderCards();
            },
          }),
        ]),
      );
      return;
    }

    gridSlot.replaceChildren(
      ...items.map((art) => {
        const isLive = Boolean(art.is_live && !art.is_demo);
        const isOfficial = art.source?.trust_tier === 'official';
        const isCompared = filterState.compareIds.includes(String(art.id));
        const thumb = isLive && art.image_url
          ? el('img', {
              className: 'sm-ai-card-thumb',
              src: art.image_url,
              alt: art.title,
              loading: 'lazy',
              onError: (e) => { e.currentTarget.style.display = 'none'; },
            })
          : null;

        return el('article', { className: 'sm-ai-card sm-ai-card-hover sm-ai-news-card' }, [
          thumb,
          el('div', { className: 'sm-ai-meta-row' }, [
            art.is_demo
              ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') })
              : el('span', {
                  className: `sm-ai-badge ${isOfficial ? 'sm-ai-badge-official' : 'sm-ai-badge-live'}`,
                  textContent: isOfficial ? 'OFFICIAL RBI' : 'LIVE',
                }),
            isLive ? sentimentBadge(art.sentiment) : null,
            el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: String(art.primary_topic || '').replace(/_/g, ' ') }),
          ]),
          el('h3', { className: 'sm-ai-h3', textContent: art.title }),
          el('p', { className: 'sm-ai-muted', style: 'margin: 0; font-size: 0.85rem;', textContent: art.excerpt }),
          el('div', { className: 'sm-ai-small', textContent: `${art.source?.name || t(dict, 'source_label')} • ${formatIST(art.published_at)}` }),
          el('div', { className: 'sm-ai-card-actions' }, [
            el('button', {
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: t(dict, 'read_explainer'),
              onClick: () => {
                if (isLive) openLiveExplainModal(context, dict, lang, art, signal);
                else {
                  setSelectedArticleId(art.id);
                  navigate(context, `/news/${art.id}`);
                }
              },
            }),
            el('button', {
              className: 'sm-ai-btn',
              textContent: t(dict, 'my_impact'),
              onClick: () => {
                if (isLive) {
                  setSelectedLiveArticle(art);
                  navigate(context, '/impact');
                } else {
                  setSelectedLiveArticle(null);
                  setSelectedArticleId(art.id);
                  navigate(context, `/impact/${art.id}`);
                }
              },
            }),
            isLive
              ? el('a', {
                  className: 'sm-ai-btn',
                  href: art.canonical_url,
                  target: '_blank',
                  rel: 'noopener noreferrer',
                  textContent: 'Original ↗',
                  style: 'text-decoration: none;',
                })
              : null,
            el('button', {
              className: `sm-ai-btn ${isCompared ? 'sm-ai-btn-active' : ''}`,
              textContent: isCompared ? 'Selected' : 'Compare',
              onClick: () => {
                const sid = String(art.id);
                if (filterState.compareIds.includes(sid)) {
                  filterState.compareIds = filterState.compareIds.filter((x) => x !== sid);
                } else if (filterState.compareIds.length < 2) {
                  filterState.compareIds.push(sid);
                } else {
                  filterState.compareIds = [filterState.compareIds[1], sid];
                }
                renderComparePanel();
                renderCards();
              },
            }),
            !isLive
              ? el('button', {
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
                })
              : null,
          ]),
        ]);
      }),
    );
  }

  let debounceTimer = null;
  searchInput.addEventListener('input', () => {
    filterState.search = searchInput.value.trim();
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(renderCards, 150);
  });
  topicSelect.addEventListener('change', () => { filterState.topic = topicSelect.value; renderCards(); });
  sortSelect.addEventListener('change', () => { filterState.sort = sortSelect.value; renderCards(); });

  // Render full shell IMMEDIATELY — never stall on a blank green box!
  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: t(dict, 'module_title') }),
        el('div', { className: 'sm-ai-muted', textContent: 'Real-time Indian market headlines, RBI official releases, structured explainers & personal impact.' }),
      ]),
      el('div', { className: 'sm-ai-header-actions' }, [
        el('button', { className: 'sm-ai-btn', textContent: t(dict, 'chat_title'), onClick: () => navigate(context, '/chat') }),
        el('button', { className: 'sm-ai-btn', textContent: t(dict, 'scam_title'), onClick: () => navigate(context, '/scam-detector') }),
      ]),
    ]),
    el('div', { className: 'sm-ai-live-bar' }, [
      el('div', { style: 'display: flex; align-items: center; gap: 6px; flex-wrap: wrap;' }, [
        el('span', { className: 'sm-ai-live-dot' }),
        el('strong', { style: 'font-size: 0.85rem;', textContent: 'Live Free Financial Feed' }),
        liveStatusText,
      ]),
      refreshBtn,
    ]),
    briefingSlot,
    tabsBar,
    el('div', { className: 'sm-ai-toolbar', style: 'grid-template-columns: 2fr 1fr 1fr;' }, [searchInput, topicSelect, sortSelect]),
    compareSlot,
    gridSlot,
  );

  let dashboardCache = null;

  async function fetchLive(force = false) {
    refreshBtn.disabled = true;
    refreshBtn.textContent = force ? 'Refreshing...' : 'Loading...';
    try {
      const data = await callApi(
        context,
        `/news/live?language=${lang}&limit=36${force ? '&refresh=true' : ''}`,
        {},
        signal,
      );
      liveItems = data?.items || [];
      liveMeta = {
        fetched_at: data?.fetched_at,
        feeds_ok: data?.feeds_ok || 0,
        feeds_total: data?.feeds_total || 0,
        is_live: Boolean(data?.is_live),
      };
      liveStatusText.textContent = liveMeta.is_live
        ? `• ${liveMeta.feeds_ok}/${liveMeta.feeds_total} sources active • ${liveItems.length} stories • Updated ${formatIST(liveMeta.fetched_at)}`
        : '• Live RSS temporarily unreachable — showing demo scenarios.';
      if (!liveMeta.is_live && demoItems.length) {
        filterState.tab = 'demo';
      }
      renderBriefing(liveItems, dashboardCache);
      renderCards();
      if (force) notify(context, `Live feed refreshed (${liveItems.length} stories).`, 'success');
    } catch (err) {
      if (err.name === 'AbortError') return;
      liveStatusText.textContent = `• Live feed error: ${err.message}`;
      if (filterState.tab === 'live' && demoItems.length) {
        filterState.tab = 'demo';
        renderCards();
      }
    } finally {
      refreshBtn.disabled = false;
      refreshBtn.textContent = '↻ Refresh Live News';
    }
  }

  async function fetchDemo() {
    try {
      const [dash, feed] = await Promise.all([
        callApi(context, `/dashboard?language=${lang}`, {}, signal).catch(() => null),
        callApi(context, `/news?page=1&page_size=24&language=${lang}&sort=trending`, {}, signal).catch(() => ({ items: [] })),
      ]);
      dashboardCache = dash;
      demoItems = feed?.items || [];
      renderBriefing(liveItems, dashboardCache);
      if (filterState.tab === 'demo' || (!liveMeta.is_live && demoItems.length)) {
        renderCards();
      }
    } catch {
      /* non-fatal: live news stays visible */
    }
  }

  // Kick off live feed AND demo DB scenarios independently (non-blocking!)
  fetchLive(false);
  fetchDemo();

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
    setSelectedArticleId(articleId);
  } catch (err) {
    if (err.name === 'AbortError') return;
    if (err.status === 404 && getSelectedArticleId() === Number(articleId)) {
      setSelectedArticleId(null);
    }
    root.replaceChildren(
      el('div', { className: 'sm-ai-error' }, [
        el('h3', { className: 'sm-ai-h3', textContent: err.status === 404 ? 'Article Not Available' : t(dict, 'error_generic') }),
        el('p', { textContent: err.status === 404 ? 'This article could not be found. Please choose another article from Financial News.' : err.message }),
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
          onClick: () => {
            setSelectedArticleId(article.id);
            navigate(context, `/impact/${article.id}`);
          },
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
        el('button', {
          className: 'sm-ai-btn',
          textContent: article.is_bookmarked ? t(dict, 'bookmarked') : t(dict, 'bookmark'),
          onClick: async (e) => {
            try {
              await callApi(context, '/bookmarks', {
                method: 'POST',
                body: JSON.stringify({ article_id: article.id }),
              });
              article.is_bookmarked = true;
              e.currentTarget.textContent = t(dict, 'bookmarked');
              notify(context, 'Article bookmarked.', 'success');
            } catch (err) {
              notify(context, err.message || 'Sign in required to bookmark.', 'error');
            }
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
async function renderImpactPickerView(root, state, signal) {
  const { context, dict } = state;
  const lang = state.lang;
  let pickerTab = 'live'; // 'live' | 'saved'
  let liveItems = [];
  let savedItems = [];
  let query = '';

  const searchBox = el('input', {
    className: 'sm-ai-input',
    type: 'search',
    placeholder: 'Search financial news articles to analyze...',
    style: 'max-width: 440px;',
  });
  const listSlot = el('div', { className: 'sm-ai-grid-2' }, [
    el('div', { className: 'sm-ai-skeleton' }),
    el('div', { className: 'sm-ai-skeleton' }),
  ]);

  const tabBtns = [];
  const tabsEl = el('div', { className: 'sm-ai-tabs', style: 'margin: 0;' }, [
    ['live', '● Live Real-Time News'],
    ['saved', 'Saved Database News'],
  ].map(([key, label]) => {
    const b = el('button', {
      type: 'button',
      className: `sm-ai-tab ${key === pickerTab ? 'is-active' : ''}`,
      textContent: label,
      onClick: () => {
        pickerTab = key;
        tabBtns.forEach((tb) => {
          tb.btn.className = `sm-ai-tab ${tb.key === pickerTab ? 'is-active' : ''}`;
        });
        paintList();
      },
    });
    tabBtns.push({ key, btn: b });
    return b;
  }));

  function paintList() {
    let items = pickerTab === 'live' ? liveItems : savedItems;
    if (query) {
      const q = query.toLowerCase();
      items = items.filter((a) =>
        String(a.title || '').toLowerCase().includes(q)
        || String(a.excerpt || '').toLowerCase().includes(q)
        || String(a.primary_topic || '').replace(/_/g, ' ').includes(q)
        || String(a.source?.name || '').toLowerCase().includes(q),
      );
    }
    if (!items.length) {
      listSlot.replaceChildren(
        el('div', { className: 'sm-ai-empty', style: 'grid-column: 1 / -1;' }, [
          el('p', {
            className: 'sm-ai-muted',
            textContent: pickerTab === 'live'
              ? 'No matching live news articles available right now. Try refreshing or switch to Saved Database News.'
              : 'No saved financial news articles matched your search.',
          }),
          el('button', {
            type: 'button',
            className: 'sm-ai-btn',
            textContent: 'Open Financial News',
            onClick: () => navigate(context, '/news'),
          }),
        ]),
      );
      return;
    }

    listSlot.replaceChildren(
      ...items.slice(0, 12).map((art) => {
        const isLive = pickerTab === 'live';
        return el('article', { className: 'sm-ai-card sm-ai-card-hover sm-ai-news-card' }, [
          el('div', { className: 'sm-ai-meta-row' }, [
            isLive
              ? el('span', { className: 'sm-ai-badge sm-ai-badge-live', textContent: 'LIVE' })
              : (art.is_demo ? el('span', { className: 'sm-ai-badge sm-ai-badge-demo', textContent: t(dict, 'demo_badge') }) : null),
            el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: String(art.primary_topic || '').replace(/_/g, ' ') }),
          ]),
          el('h3', { className: 'sm-ai-h3', textContent: art.title }),
          el('div', { className: 'sm-ai-small', textContent: `${art.source?.name || 'Source'} • ${formatIST(art.published_at)}` }),
          el('div', { className: 'sm-ai-card-actions' }, [
            el('button', {
              type: 'button',
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: 'Analyze My Impact →',
              onClick: () => {
                if (isLive) {
                  setSelectedLiveArticle(art);
                  navigate(context, '/impact');
                } else {
                  setSelectedLiveArticle(null);
                  setSelectedArticleId(art.id);
                  navigate(context, `/impact/${art.id}`);
                }
              },
            }),
            !isLive
              ? el('button', {
                  type: 'button',
                  className: 'sm-ai-btn',
                  textContent: t(dict, 'read_explainer'),
                  onClick: () => navigate(context, `/news/${art.id}`),
                })
              : null,
          ]),
        ]);
      }),
    );
  }

  searchBox.addEventListener('input', () => {
    query = searchBox.value.trim();
    paintList();
  });

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: 'My Financial Impact' }),
        el('div', { className: 'sm-ai-muted', textContent: 'Choose any financial news article below to see personalized wallet, loan, investor & Surat impact.' }),
      ]),
      el('button', {
        type: 'button',
        className: 'sm-ai-btn',
        textContent: 'Browse Full News Feed →',
        onClick: () => navigate(context, '/news'),
      }),
    ]),
    el('div', { className: 'sm-ai-card', style: 'margin-bottom: 16px;' }, [
      el('div', { style: 'display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px;' }, [
        tabsEl,
        searchBox,
      ]),
    ]),
    listSlot,
  );

  // Load both live RSS news AND saved DB news dynamically (no hardcoded ID, no auto-select!)
  const livePromise = callApi(context, `/news/live?language=${lang}&limit=16`, {}, signal)
    .then((d) => {
      liveItems = d?.items || [];
      if (pickerTab === 'live') paintList();
    })
    .catch(() => {
      if (pickerTab === 'live') paintList();
    });

  const savedPromise = callApi(context, `/news?page=1&page_size=24&language=${lang}&sort=latest`, {}, signal)
    .then((d) => {
      savedItems = d?.items || [];
      if (pickerTab === 'saved' || (!liveItems.length && savedItems.length)) paintList();
    })
    .catch(() => {
      if (pickerTab === 'saved') paintList();
    });

  await Promise.allSettled([livePromise, savedPromise]);
}

async function renderLiveImpactView(root, state, liveArticle, signal) {
  const { context, dict } = state;
  const lang = state.lang;
  let perspective = 'profile';
  let personalization = true;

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
      const kpis = calcType === 'expense-impact'
        ? [
            ['Original / month', formatINR(r.previous_expense)],
            ['Revised / month', formatINR(r.new_expense)],
            ['Monthly Change', formatINR(r.monthly_difference)],
            ['Annual Change', formatINR(r.annual_difference)],
          ]
        : [
            ['EMI at 8.50%', formatINR(r.previous_emi)],
            ['EMI at 8.75%', formatINR(r.new_emi)],
            ['Monthly Diff', formatINR(r.monthly_difference)],
            ['Annual Diff', formatINR(r.annual_difference)],
          ];
      calcResultSlot.replaceChildren(
        el('div', { style: 'margin-top: 12px;' }, [
          badge,
          el('div', { className: 'sm-ai-kpi-grid' }, kpis.map(([lbl, val]) =>
            el('div', { className: 'sm-ai-kpi' }, [
              el('div', { className: 'sm-ai-kpi-label', textContent: lbl }),
              el('div', { className: 'sm-ai-kpi-val', textContent: val }),
            ]),
          )),
        ]),
      );
    } catch (err) {
      if (err.name !== 'AbortError') calcResultSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  async function loadImpact() {
    impactSlot.replaceChildren(el('div', { className: 'sm-ai-skeleton' }));
    try {
      const data = await callApi(context, '/news/live/impact', {
        method: 'POST',
        body: JSON.stringify({
          title: liveArticle.title,
          excerpt: liveArticle.excerpt || '',
          source_name: liveArticle.source_name || 'Live Source',
          topic: liveArticle.topic || 'stock_market',
          sentiment: liveArticle.sentiment || 'neutral',
          canonical_url: liveArticle.canonical_url || null,
          language: lang,
          perspective,
          personalization,
        }),
      }, signal);

      impactSlot.replaceChildren(
        el('div', { className: 'sm-ai-card' }, [
          el('div', { className: 'sm-ai-meta-row' }, [
            el('span', { className: 'sm-ai-badge sm-ai-badge-live', textContent: 'LIVE NEWS' }),
            el('span', { className: badgeClassForRelevance(data.relevance_label), textContent: `Relevance: ${data.relevance_label}` }),
            el('span', { className: 'sm-ai-badge sm-ai-badge-info', textContent: `Mode: ${data.personalization_mode}` }),
          ]),
          el('h2', { className: 'sm-ai-h2', style: 'margin: 10px 0 6px;', textContent: liveArticle.title }),
          el('div', { className: 'sm-ai-small', textContent: `${liveArticle.source_name || 'Source'} • ${formatIST(liveArticle.published_at)}` }),
          data.policy_vs_lender_note
            ? el('p', { className: 'sm-ai-muted', style: 'margin-top: 10px;', textContent: data.policy_vs_lender_note })
            : null,
          data.matched_factors?.length
            ? el('div', { className: 'sm-ai-small', style: 'margin-top: 8px;', textContent: `Matched preferences: ${data.matched_factors.join(' • ')}` })
            : null,
          el('div', { className: 'sm-ai-header-actions', style: 'margin-top: 12px;' }, [
            el('button', {
              type: 'button',
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: t(dict, 'ask_smartmoney'),
              onClick: () => {
                const prompt = `Explain the personal financial impact of this news: "${liveArticle.title}"`;
                if (context?.openChat) context.openChat({ type: 'general', id: null, prompt });
                else navigate(context, '/chat');
              },
            }),
            el('button', {
              type: 'button',
              className: 'sm-ai-btn',
              textContent: t(dict, 'learn_topic'),
              onClick: () => navigate(context, `/learn/${data.primary_topic}`),
            }),
            el('button', {
              type: 'button',
              className: 'sm-ai-btn',
              textContent: t(dict, 'take_quiz'),
              onClick: () => navigate(context, `/quiz/${data.primary_topic}`),
            }),
            liveArticle.canonical_url
              ? el('a', {
                  className: 'sm-ai-btn',
                  href: liveArticle.canonical_url,
                  target: '_blank',
                  rel: 'noopener noreferrer',
                  textContent: 'Original Source ↗',
                  style: 'text-decoration: none;',
                })
              : null,
          ]),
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
                  type: 'button',
                  className: 'sm-ai-btn',
                  textContent: perspective === p.id ? 'Active' : 'Preview Perspective',
                  onClick: () => {
                    perspective = p.id;
                    loadImpact();
                  },
                }),
                el('button', {
                  type: 'button',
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
          el('div', { className: 'sm-ai-header-actions', style: 'margin-top: 8px;' }, [
            el('button', {
              type: 'button',
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: 'EMI: ₹5L / 60m (8.50% → 8.75%)',
              onClick: () => runCalc('emi', { principal: 500000, annual_rate: 8.5, months: 60, rate_change: 0.25 }),
            }),
            ...[5, 10, 15].map((pct) =>
              el('button', {
                type: 'button',
                className: 'sm-ai-btn',
                textContent: `Expense ₹4,000 (+${pct}%)`,
                onClick: () => runCalc('expense-impact', { monthly_expense: 4000, percentage_change: pct }),
              }),
            ),
            el('button', {
              type: 'button',
              className: 'sm-ai-btn',
              textContent: 'Open Full Calculator',
              onClick: () => navigate(context, data.suggested_calculator?.route || '/calculators'),
            }),
          ]),
          calcResultSlot,
        ]),
      );
    } catch (err) {
      if (err.name !== 'AbortError') impactSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: 'My Financial Impact' }),
        el('div', { className: 'sm-ai-muted', textContent: 'Dynamic analysis for your selected live financial news article.' }),
      ]),
      el('div', { className: 'sm-ai-header-actions' }, [
        el('button', {
          type: 'button',
          className: 'sm-ai-btn',
          textContent: '← Change Article',
          onClick: () => {
            clearSelectedArticles();
            navigate(context, '/impact');
          },
        }),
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

async function renderImpactView(root, state, articleId, signal) {
  const { context, dict } = state;
  const lang = state.lang;

  if (!articleId) {
    await renderImpactPickerView(root, state, signal);
    return;
  }

  setSelectedLiveArticle(null);
  setSelectedArticleId(articleId);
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
      if (err.name === 'AbortError') return;
      if (err.status === 404) {
        setSelectedArticleId(null);
        impactSlot.replaceChildren(
          el('div', { className: 'sm-ai-card', style: 'text-align: center; padding: 32px 24px;' }, [
            el('h2', { className: 'sm-ai-h2', textContent: 'Article Not Available' }),
            el('p', {
              className: 'sm-ai-muted',
              style: 'margin: 10px auto 16px; max-width: 500px;',
              textContent: 'The selected article is no longer available. Please select a financial news article from the Financial News section.',
            }),
            el('button', {
              className: 'sm-ai-btn sm-ai-btn-primary',
              textContent: 'Browse Financial News',
              onClick: () => navigate(context, '/news'),
            }),
          ]),
        );
        return;
      }
      impactSlot.replaceChildren(el('div', { className: 'sm-ai-error', textContent: err.message }));
    }
  }

  root.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: `${t(dict, 'my_impact')} — Article #${articleId}` }),
        el('div', { className: 'sm-ai-muted', textContent: 'News-to-Wallet impact across roles, calculators, and local economy.' }),
      ]),
      el('div', { className: 'sm-ai-header-actions' }, [
        el('button', {
          type: 'button',
          className: 'sm-ai-btn',
          textContent: '← Change Article',
          onClick: () => {
            clearSelectedArticles();
            navigate(context, '/impact');
          },
        }),
        el('button', { className: 'sm-ai-btn', textContent: 'Explainer', onClick: () => navigate(context, `/news/${articleId}`) }),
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
  let activeContextType = payload?.id ? (payload?.type || 'article') : 'general';
  let activeContextId = payload?.id !== undefined && payload?.id !== null ? String(payload.id) : null;
  const controller = new AbortController();

  function closeDrawer() {
    if (typeof payload?.onClose === 'function') {
      payload.onClose();
    } else if (typeof context?.closeChat === 'function') {
      context.closeChat();
    } else if (compact && container) {
      container.style.display = 'none';
      container.replaceChildren();
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Escape' && compact) {
      closeDrawer();
    }
  }
  if (compact) {
    window.addEventListener('keydown', handleKeyDown);
  }

  const messagesBox = el('div', { className: 'sm-ai-chat-messages' });
  const contextBar = el('div');

  function refreshContextBar() {
    if (activeContextId && activeContextType === 'article') {
      contextBar.replaceChildren(
        el('div', { className: 'sm-ai-context-chip' }, [
          el('span', { textContent: `Context: article #${activeContextId}` }),
          el('button', {
            type: 'button',
            className: 'sm-ai-context-clear',
            textContent: 'Switch to General',
            onClick: () => {
              activeContextType = 'general';
              activeContextId = null;
              sessionId = null;
              refreshContextBar();
              appendMessage(
                'assistant',
                'Switched to General Mode! Ask me about latest news, stocks, SIPs, EMI, taxes, scams, or personal finance.',
              );
            },
          }),
        ]),
      );
    } else {
      contextBar.replaceChildren(
        el('div', { style: 'font-size: 0.72rem; opacity: 0.82;', textContent: t(dict, 'chat_general_mode') || 'General Mode' }),
      );
    }
  }
  refreshContextBar();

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
        bubble.appendChild(el('div', { className: 'sm-ai-small', style: 'margin-top: 8px; border-top: 1px solid #DFE8E2; padding-top: 6px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px;' }, [
          el('strong', { textContent: 'Sources: ' }),
          ...extra.sources.slice(0, 5).map((s) => {
            const label = String(s.title || s.url || 'Source').slice(0, 48);
            if (s.article_id) {
              return el('button', {
                type: 'button',
                className: 'sm-ai-source-chip',
                textContent: label,
                onClick: () => navigate(context, `/news/${s.article_id}`),
              });
            }
            if (typeof s.url === 'string' && s.url.startsWith('/')) {
              return el('button', {
                type: 'button',
                className: 'sm-ai-source-chip',
                textContent: label,
                onClick: () => navigate(context, s.url),
              });
            }
            if (typeof s.url === 'string' && /^https?:\/\//i.test(s.url)) {
              return el('a', {
                className: 'sm-ai-source-chip',
                href: s.url,
                target: '_blank',
                rel: 'noopener noreferrer',
                textContent: `${label} ↗`,
              });
            }
            return el('span', { className: 'sm-ai-source-chip', textContent: label });
          }),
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
          context_type: activeContextType,
          context_id: activeContextId,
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
        contextBar,
      ]),
      el('div', { className: 'sm-ai-chat-head-actions' }, [
        el('button', {
          type: 'button',
          className: 'sm-ai-btn',
          style: 'padding: 4px 10px; font-size: 0.75rem;',
          textContent: t(dict, 'chat_new'),
          onClick: () => {
            sessionId = null;
            activeContextType = 'general';
            activeContextId = null;
            refreshContextBar();
            messagesBox.replaceChildren();
            appendMessage(
              'assistant',
              'Started a new general chat! Ask about today\'s news, stocks, SIPs, EMI, inflation, taxes, or scam safety.',
            );
          },
        }),
        compact || typeof payload?.onClose === 'function' || typeof context?.closeChat === 'function'
          ? el('button', {
              type: 'button',
              className: 'sm-ai-chat-close',
              textContent: '×',
              title: t(dict, 'chat_close') || 'Close chat',
              'aria-label': t(dict, 'chat_close') || 'Close chat',
              onClick: closeDrawer,
            })
          : null,
      ]),
    ]),
    messagesBox,
    historyToggle,
    form,
  ]);

  appendMessage(
    'assistant',
    activeContextId
      ? `Ask me about ${activeContextType} #${activeContextId}, or ask any general question (like "today's news", SIPs, EMI, or stocks). Click "Switch to General" anytime.`
      : 'Welcome to Ask SmartMoney (Free General Mode)! Ask about today\'s financial news, stocks, SIPs, mutual funds, repo rate, EMI, inflation, taxes, or scam safety.',
  );

  if (payload?.prompt) submitMessage(payload.prompt);

  if (compact) {
    container.replaceChildren(panel);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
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

  const providerBadge = el('span', { className: 'sm-ai-provider-pill', textContent: '● Free Live-Grounded AI' });
  const devGuideSlot = el('div');

  callApi(context, '/chat/status', {}, controller.signal)
    .then((st) => {
      if (!st) return;
      providerBadge.textContent = st.external_llm_connected
        ? `● ${st.active_label}`
        : '● Free Live-Grounded Assistant (No Key Needed)';
      if (!compact && st.free_key_options?.length) {
        devGuideSlot.replaceChildren(
          el('details', { className: 'sm-ai-details' }, [
            el('summary', { textContent: 'Developer: Add Free LLM Key (Optional)' }),
            el('p', { className: 'sm-ai-small', style: 'margin: 6px 0;', textContent: 'This chatbot already runs 100% free with live RSS news, EMI/SIP calculators & scam checks. To upgrade to open-ended LLM replies at ₹0, add any free key in member2-ai/.env:' }),
            el('ul', { className: 'sm-ai-list' }, st.free_key_options.map((opt) =>
              el('li', { className: 'sm-ai-small' }, [
                el('a', { className: 'sm-ai-link', href: opt.url, target: '_blank', rel: 'noopener noreferrer', textContent: opt.name }),
                document.createTextNode(` → ${opt.env_var} (${opt.model})`),
              ]),
            )),
          ]),
        );
      }
    })
    .catch(() => {});

  const suggested = [
    "Today's latest news",
    'Latest RBI news',
    'SIP 5000 for 10 years at 12%',
    'EMI 500000 at 8.5% for 60 months',
    'Check scam: CBI digital arrest video call pay now',
    'Tell me about RELIANCE.NS',
  ];

  container.replaceChildren(
    el('div', { className: 'sm-ai-header' }, [
      el('div', {}, [
        el('h1', { className: 'sm-ai-h1', textContent: t(dict, 'chat_title') }),
        el('div', { className: 'sm-ai-meta-row', style: 'margin-top: 6px;' }, [
          providerBadge,
          el('span', { className: 'sm-ai-muted', textContent: t(dict, 'chat_subtitle') }),
        ]),
      ]),
      el('button', { className: 'sm-ai-btn', textContent: `← ${t(dict, 'back_to_news')}`, onClick: () => navigate(context, '/news') }),
    ]),
    el('div', { className: 'sm-ai-chat-layout' }, [
      el('aside', { className: 'sm-ai-card' }, [
        el('h3', { className: 'sm-ai-h3', textContent: 'Try Quick Prompts' }),
        el('div', { style: 'display:grid; gap:6px; margin-top:10px;' }, suggested.map((q) =>
          el('button', {
            className: 'sm-ai-btn',
            style: 'justify-content:flex-start; text-align:left; font-size:0.8rem;',
            textContent: q,
            onClick: () => submitMessage(q),
          }),
        )),
        devGuideSlot,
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
 * View 4: /scam-detector (with VS Code-style Tab Auto-Correct & Fuzzy Check)
 * -------------------------------------------------------------------------- */
const SCAM_DICT = [
  'millionaire', 'billionaire', 'crorepati', 'lakhpati', 'wealthy', 'course', 'courses',
  'guaranteed', 'guarantee', 'assured', 'promise', 'promised', 'profit', 'profits',
  'return', 'returns', 'double', 'triple', 'income', 'salary', 'money', 'investment',
  'invest', 'investor', 'trading', 'trade', 'trader', 'crypto', 'forex', 'binary',
  'stock', 'stocks', 'share', 'shares', 'telegram', 'whatsapp', 'channel', 'group',
  'mentorship', 'mentor', 'coaching', 'workshop', 'webinar', 'masterclass', 'program',
  'signals', 'signal', 'secret', 'formula', 'strategy', 'password', 'passcode', 'account',
  'blocked', 'block', 'suspended', 'suspend', 'expired', 'expire', 'verify', 'verification',
  'update', 'urgent', 'urgency', 'immediately', 'instant', 'today', 'tonight', 'arrest',
  'digital', 'police', 'customs', 'parcel', 'courier', 'laundering', 'warrant', 'officer',
  'deposit', 'withdraw', 'withdrawal', 'transfer', 'payment', 'refund', 'reward', 'cashback',
  'bonus', 'lottery', 'winner', 'prize', 'commission', 'registration', 'processing',
  'clearance', 'advance', 'month', 'months', 'week', 'weeks', 'daily', 'overnight', 'quick',
  'quickly', 'fast', 'easy', 'join', 'joining', 'enroll', 'limited', 'seats', 'slots',
  'exclusive', 'premium', 'receive', 'credit', 'debit', 'banking', 'loan', 'approval',
  'approved', 'offer', 'aadhaar', 'download', 'install', 'anydesk', 'teamviewer',
  'quicksupport', 'electricity', 'disconnected', 'challan', 'fastag', 'youtube', 'review',
  'prepaid', 'experience', 'earning', 'become', 'freedom', 'financial', 'scheme',
  'opportunity', 'jackpot', 'phishing', 'reminder', 'official', 'government',
];
const SCAM_DICT_SET = new Set(SCAM_DICT);
const SCAM_SKIP_WORDS = new Set([
  'this', 'that', 'with', 'from', 'have', 'will', 'your', 'they', 'them', 'then', 'than',
  'what', 'when', 'where', 'which', 'would', 'could', 'should', 'about', 'after', 'before',
  'want', 'give', 'send', 'make', 'take', 'need', 'know', 'like', 'just', 'only', 'also',
  'some', 'more', 'most', 'very', 'much', 'many', 'into', 'over', 'under', 'been', 'being',
  'here', 'there', 'their', 'these', 'those', 'does', 'done', 'doing', 'going', 'good',
  'best', 'next', 'last', 'first', 'call', 'text', 'help', 'please', 'sorry', 'thank',
  'thanks', 'hello', 'meeting', 'friday', 'budget', 'household', 'savings', 'scheduled',
  'quarterly', 'never', 'banks', 'asks', 'note', 'four', 'five', 'three', 'zero', 'seven',
  'eight', 'nine', 'hundred', 'thousand', 'lakh', 'crore', 'rich', 'paid', 'free', 'part',
  'time', 'online', 'work', 'home', 'days', 'scam', 'fraud', 'fake', 'alert', 'safety',
]);
const SCAM_EXACT_TYPOS = {
  millanor: 'millionaire', milloner: 'millionaire', millonair: 'millionaire',
  millionair: 'millionaire', millioner: 'millionaire', bilionar: 'billionaire',
  billioner: 'billionaire', crorepaty: 'crorepati', crorpati: 'crorepati',
  lakhpaty: 'lakhpati', coursh: 'course', cours: 'course', corse: 'course',
  cource: 'course', guarenteed: 'guaranteed', garanted: 'guaranteed',
  garenteed: 'guaranteed', guarented: 'guaranteed', profyt: 'profit', proft: 'profit',
  mony: 'money', telegrm: 'telegram', telgram: 'telegram', whastapp: 'whatsapp',
  wattsapp: 'whatsapp', whatsap: 'whatsapp', watsapp: 'whatsapp', doble: 'double',
  duble: 'double', pasword: 'password', passwrd: 'password', acount: 'account',
  accnt: 'account', verfy: 'verify', varify: 'verify', immediatly: 'immediately',
  imediatly: 'immediately', urgnt: 'urgent', bllock: 'block', blok: 'block',
  scme: 'scheme', schem: 'scheme', scem: 'scam', scamm: 'scam', frad: 'fraud',
  froud: 'fraud', recieve: 'receive', receve: 'receive', withdrw: 'withdraw',
  widraw: 'withdraw', depost: 'deposit', invst: 'invest', investmnt: 'investment',
  mentrship: 'mentorship', webnar: 'webinar', lotery: 'lottery', casback: 'cashback',
  refnd: 'refund', instnt: 'instant', aprov: 'approve', aproved: 'approved',
  chalan: 'challan', coustms: 'customs', parcl: 'parcel', arresst: 'arrest',
  arest: 'arrest', secrt: 'secret', formla: 'formula', moth: 'month', mnth: 'month',
  wekk: 'week', daly: 'daily', jion: 'join', erning: 'earning', paidd: 'paid',
  paymnt: 'payment', trnsfer: 'transfer', comission: 'commission',
};

function levenshtein(a, b) {
  const m = a.length;
  const n = b.length;
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = 0; i <= m; i += 1) dp[i][0] = i;
  for (let j = 0; j <= n; j += 1) dp[0][j] = j;
  for (let i = 1; i <= m; i += 1) {
    for (let j = 1; j <= n; j += 1) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost);
    }
  }
  return dp[m][n];
}

function findWordCorrection(word) {
  const low = word.toLowerCase();
  if (low.length < 4 || SCAM_DICT_SET.has(low) || SCAM_SKIP_WORDS.has(low)) return null;
  if (SCAM_EXACT_TYPOS[low]) return SCAM_EXACT_TYPOS[low];
  if (low.length < 5) return null;
  let bestWord = null;
  let bestDist = Infinity;
  const maxAllowed = low.length >= 8 ? 3 : 2;
  for (const cand of SCAM_DICT) {
    if (cand[0] !== low[0] || Math.abs(cand.length - low.length) > 3) continue;
    const d = levenshtein(low, cand);
    if (d > 0 && d <= maxAllowed && d < bestDist) {
      bestDist = d;
      bestWord = cand;
    }
  }
  return bestWord;
}

function findWordSuggestions(text, cursorPos) {
  const fixes = [];
  const wordRegex = /\b[A-Za-z]{4,18}\b/g;
  let match;
  while ((match = wordRegex.exec(text)) !== null) {
    const raw = match[0];
    const start = match.index;
    const end = start + raw.length;
    const corrected = findWordCorrection(raw);
    if (corrected && corrected !== raw.toLowerCase()) {
      fixes.push({ type: 'typo', start, end, original: raw, replacement: corrected });
    }
  }
  if (fixes.length > 0) return fixes;

  // VS Code-style prefix completion for the active word at cursor
  const before = text.slice(0, cursorPos);
  const pm = before.match(/([A-Za-z]{4,14})$/);
  if (pm) {
    const prefix = pm[1];
    const low = prefix.toLowerCase();
    if (!SCAM_DICT_SET.has(low) && !SCAM_SKIP_WORDS.has(low)) {
      const hit = SCAM_DICT.find((w) => w.startsWith(low) && w !== low);
      if (hit) {
        return [{
          type: 'complete',
          start: cursorPos - prefix.length,
          end: cursorPos,
          original: prefix,
          replacement: hit,
        }];
      }
    }
  }
  return [];
}

function renderScamView(root, state, signal) {
  const { context, dict } = state;
  const lang = state.lang;

  const textarea = el('textarea', {
    className: 'sm-ai-textarea',
    rows: '5',
    placeholder: `${t(dict, 'scam_placeholder')} (Tip: misspelled words show VS Code-style Tab fixes!)`,
    spellcheck: 'true',
  });
  const autocorrectBar = el('div', { className: 'sm-ai-autocorrect-bar is-hidden' });
  let currentSuggestions = [];

  function applySuggestion(item) {
    const val = textarea.value;
    const replacement = /^[A-Z]/.test(item.original)
      ? item.replacement[0].toUpperCase() + item.replacement.slice(1)
      : item.replacement;
    textarea.value = val.slice(0, item.start) + replacement + val.slice(item.end);
    const nextPos = item.start + replacement.length;
    textarea.focus();
    textarea.setSelectionRange(nextPos, nextPos);
    notify(context, `Auto-corrected: ${item.original} → ${replacement}`, 'success');
    updateAutocorrectBar();
  }

  function applyAllFixes() {
    const typos = currentSuggestions.filter((s) => s.type === 'typo');
    if (!typos.length) return;
    let val = textarea.value;
    for (let i = typos.length - 1; i >= 0; i -= 1) {
      const item = typos[i];
      const replacement = /^[A-Z]/.test(item.original)
        ? item.replacement[0].toUpperCase() + item.replacement.slice(1)
        : item.replacement;
      val = val.slice(0, item.start) + replacement + val.slice(item.end);
    }
    textarea.value = val;
    textarea.focus();
    notify(context, `Fixed ${typos.length} spelling suggestion(s).`, 'success');
    updateAutocorrectBar();
  }

  function updateAutocorrectBar() {
    const cursor = textarea.selectionStart ?? textarea.value.length;
    currentSuggestions = findWordSuggestions(textarea.value, cursor);
    if (!currentSuggestions.length) {
      autocorrectBar.className = 'sm-ai-autocorrect-bar is-hidden';
      autocorrectBar.replaceChildren();
      return;
    }
    autocorrectBar.className = 'sm-ai-autocorrect-bar';
    const isComplete = currentSuggestions[0].type === 'complete';
    autocorrectBar.replaceChildren(
      el('span', { style: 'font-weight: 700;', textContent: isComplete ? 'Complete:' : 'Auto-correct:' }),
      ...currentSuggestions.slice(0, 5).map((s) =>
        el('button', {
          type: 'button',
          className: 'sm-ai-fix-chip',
          title: 'Click or press Tab to apply',
          onClick: () => applySuggestion(s),
        }, [
          el('span', { className: isComplete ? 'sm-ai-small' : 'sm-ai-fix-old', textContent: s.original }),
          document.createTextNode(' → '),
          el('span', { className: 'sm-ai-fix-new', textContent: s.replacement }),
        ]),
      ),
      el('span', { className: 'sm-ai-small', style: 'margin-left: auto; display: inline-flex; align-items: center; gap: 5px;' }, [
        document.createTextNode('Press '),
        el('kbd', { className: 'sm-ai-kbd', textContent: 'Tab' }),
        document.createTextNode(currentSuggestions.length > 1 ? ' to fix' : ' to accept'),
      ]),
      currentSuggestions.filter((s) => s.type === 'typo').length > 1
        ? el('button', {
            type: 'button',
            className: 'sm-ai-fix-chip',
            textContent: `Fix All (${currentSuggestions.length})`,
            onClick: applyAllFixes,
          })
        : null,
    );
  }

  textarea.addEventListener('input', updateAutocorrectBar);
  textarea.addEventListener('keyup', updateAutocorrectBar);
  textarea.addEventListener('click', updateAutocorrectBar);
  textarea.addEventListener('keydown', (e) => {
    if (e.key === 'Tab' && currentSuggestions.length > 0) {
      e.preventDefault();
      // Prefer fixing the word under the cursor; otherwise fix the first suggestion
      const cur = textarea.selectionStart ?? 0;
      const underCursor = currentSuggestions.find((s) => cur >= s.start && cur <= s.end);
      applySuggestion(underCursor || currentSuggestions[0]);
    }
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

      const score = Math.max(0, Math.min(100, Number(res.risk_score) || 0));
      const meter = el('div', { className: 'sm-ai-risk-meter' }, [
        el('div', { className: 'sm-ai-risk-track' }, [
          el('div', { className: 'sm-ai-risk-fill', style: `width: ${100 - score}%;` }),
        ]),
        el('div', { className: 'sm-ai-small', style: 'display:flex; justify-content:space-between; margin-top:4px;' }, [
          el('span', { textContent: '0 (No Signal)' }),
          el('strong', { textContent: `Risk Score: ${score}/100` }),
          el('span', { textContent: '100 (High Caution)' }),
        ]),
      ]);

      const urlBlock = res.url_analysis?.length
        ? el('div', { style: 'margin-top: 16px;' }, [
            el('h3', { className: 'sm-ai-h3', textContent: 'Static URL Inspection (Zero Links Opened)' }),
            el('div', { className: 'sm-ai-table-wrap', style: 'margin-top: 8px;' }, [
              el('table', { className: 'sm-ai-table' }, [
                el('thead', {}, el('tr', {}, [
                  el('th', { textContent: 'Domain String' }),
                  el('th', { textContent: 'Static Risk' }),
                  el('th', { textContent: 'Detected Signals' }),
                ])),
                el('tbody', {}, res.url_analysis.map((u) =>
                  el('tr', {}, [
                    el('td', { textContent: u.domain }),
                    el('td', {}, el('span', { className: badgeClassForRelevance(u.risk), textContent: `${String(u.risk).toUpperCase()} • Not Fetched` })),
                    el('td', { textContent: (u.flags || []).join('; ') }),
                  ]),
                )),
              ]),
            ]),
          ])
        : null;

      resultSlot.replaceChildren(
        el('div', { className: 'sm-ai-card' }, [
          el('div', { className: 'sm-ai-header', style: 'margin-bottom: 6px;' }, [
            el('div', { className: 'sm-ai-meta-row' }, [
              el('span', { className: sevBadgeClass, textContent: `Severity: ${String(res.severity).replace(/_/g, ' ').toUpperCase()} (${score}/100)` }),
              res.is_benign_warning
                ? el('span', { className: 'sm-ai-badge sm-ai-badge-info', textContent: 'Benign safety reminder detected' })
                : null,
              res.typo_corrections?.length
                ? el('span', {
                    className: 'sm-ai-badge sm-ai-badge-lime',
                    textContent: `Auto-matched typos: ${res.typo_corrections.map((c) => `${c.original}→${c.corrected}`).join(', ')}`,
                  })
                : null,
              res.redactions_applied?.length
                ? el('span', { className: 'sm-ai-badge sm-ai-badge-topic', textContent: `Redacted: ${res.redactions_applied.join(', ')}` })
                : null,
            ]),
            el('button', {
              className: 'sm-ai-btn',
              textContent: 'Copy Safety Report',
              onClick: () => {
                const report = `SmartMoney Safety Check\nSeverity: ${res.severity} (${score}/100)\nSummary: ${res.summary}\nSignals: ${(res.matches || []).map((m) => m.title).join(', ') || 'None'}\nReport fraud: 1930 / cybercrime.gov.in`;
                navigator.clipboard?.writeText(report).catch(() => {});
                notify(context, 'Safety report copied.', 'success');
              },
            }),
          ]),
          meter,
          el('p', { style: 'margin: 12px 0; font-weight: 600;', textContent: res.summary }),
          el('div', { className: 'sm-ai-small', style: 'margin-bottom: 6px;', textContent: 'Redacted Analysis Preview (sensitive values stripped, URLs NOT opened):' }),
          previewEl,
          res.normalized_preview
            ? el('div', { className: 'sm-ai-small', style: 'margin-top: 8px; padding: 8px 10px; border-radius: 10px; background: #F0F7F4; border: 1px solid #CFE3DA;' }, [
                el('strong', { textContent: 'Spell-normalized text analyzed: ' }),
                document.createTextNode(res.normalized_preview),
              ])
            : null,
          urlBlock,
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
          el('h3', { className: 'sm-ai-h3', textContent: 'Official Indian Reporting & Helplines', style: 'margin-top: 16px;' }),
          el('div', { className: 'sm-ai-helpline-grid' }, (res.official_reporting_links || []).map((l) =>
            el('a', { className: 'sm-ai-helpline-card', href: l.url, target: '_blank', rel: 'noopener noreferrer' }, [
              el('strong', { style: 'color: #13765E; font-size: 0.88rem;', textContent: `${l.name} ↗` }),
              el('div', { className: 'sm-ai-small', style: 'margin-top: 4px;', textContent: l.note }),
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
    ['Digital Arrest Scam', 'URGENT CBI Officer calling! Your Aadhaar is linked to a FedEx parcel and money laundering case. Stay on video call for digital arrest or pay clearance fee now.'],
    ['Fake Job / Task Scam', 'Part-time online job! Like YouTube videos and earn ₹5000 daily. Join our VIP Telegram group for prepaid task bonuses.'],
    ['AnyDesk KYC + Link', 'Your SBI KYC expired! Account will be blocked tonight. Download AnyDesk and click https://sbi-kyc-update.xyz/verify Share OTP 482910'],
    ['Hindi Scam Alert', 'गारंटीड मुनाफा! पैसा डबल करें। तुरंत क्लिक करें वरना बैंक खाता ब्लॉक हो जाएगा।'],
    ['Test Benign Warning', 'Safety Reminder: Banks and RBI never ask you to share your OTP, PIN, or CVV over SMS or phone calls.'],
    ['Neutral Message', 'The next quarterly budget meeting is scheduled for Friday at 4 PM to review household savings.'],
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
          onClick: () => { textarea.value = sample; updateAutocorrectBar(); runCheck(); },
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
      el('div', { className: 'sm-ai-editor-wrap' }, [
        textarea,
        autocorrectBar,
      ]),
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
    } else if (route.view === 'impact_live') {
      viewCleanup = await renderLiveImpactView(root, state, route.liveArticle, controller.signal);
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
