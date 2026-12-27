/**
 * Multilingual dictionary loader (en, hi, gu) with English fallback.
 */
const cache = new Map();

export async function loadTranslations(lang = "en") {
  const code = ["en", "hi", "gu"].includes(lang) ? lang : "en";
  if (cache.has(code)) return cache.get(code);
  const url = new URL(`../i18n/${code}.json`, import.meta.url).toString();
  try {
    const resp = await fetch(url);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    cache.set(code, data);
    return data;
  } catch (_err) {
    if (code !== "en") return loadTranslations("en");
    return {};
  }
}

export function createT(dict) {
  return (key, fallback = "") => dict?.[key] || fallback || key;
}
