# Frontend Integration Guide (Member 1 Shell → Member 3 Module)

## Served Asset URLs (Port 8002)
- Module entry: `http://localhost:8002/frontend/module.js`
- Namespaced styles: `http://localhost:8002/frontend/module.css`
- Translations: `http://localhost:8002/frontend/i18n/{en,hi,gu}.json`
- Standalone harness: `http://localhost:8002/frontend/standalone.html`

## Required Dependencies on Shell Host
- Chart.js v4 (`window.Chart`, e.g., `chart.umd.min.js` v4.4.4)
- Fonts: `Plus Jakarta Sans`, `Inter`, `Noto Sans Devanagari`, `Noto Sans Gujarati`

## Module Exports
```js
import { mount, unmount } from "http://localhost:8002/frontend/module.js";

// Mount into Member 1's main content element
await mount(mainContentEl, {
  user,               // { id, name, roles, language }
  language: "en",     // "en" | "hi" | "gu"
  theme: "light",
  apiBase: {
    core: "http://localhost:8000/api/v1/core",
    ai: "http://localhost:8001/api/v1/ai",
    market: "http://localhost:8002/api/v1/market",
    learning: "http://localhost:8003/api/v1/learning",
  },
  navigate: (path) => router.push(path),
  notify: (message, type) => toast(message, type),
  apiFetch: (url, options) => authorizedFetchReturningEnvelope(url, options),
  openChat: (payload) => chatDrawer.open(payload),
  onLanguageChange: (cb) => subscribeLang(cb), // returns unsubscribe fn
});

// Before remounting or leaving route
unmount();
```

## Owned Routes
- `/markets`
- `/stocks/:symbol`
- `/market-detective` (supports `?symbol=...&date=YYYY-MM-DD`)
- `/watchlist`
- `/portfolio` (supports `?tab=journal` and `?symbol=...`)
- `/calendar`

## CSS Isolation & Lifecycle Guarantees
- Every rule is scoped under `.sm-market-root` with prefix `sm-market-`.
- `document.body` is never modified; no duplicate global sidebar or top bar is rendered.
- `unmount()` destroys all Chart.js instances, aborts in-flight `AbortController` requests, removes event listeners, unsubscribes `onLanguageChange`, and clears the container.
