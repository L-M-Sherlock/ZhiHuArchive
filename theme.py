from __future__ import annotations

from pathlib import Path

THEME_STORAGE_KEY = "zhihu-archive-theme"

THEME_HEAD_SNIPPET = (
    "<script>"
    "(function(){"
    f"var k='{THEME_STORAGE_KEY}',p='auto';"
    "try{var s=localStorage.getItem(k);if(s==='light'||s==='dark'||s==='auto')p=s;}catch(e){}"
    "var d=p==='dark'||(p==='auto'&&window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches);"
    "var r=document.documentElement;"
    "r.dataset.theme=d?'dark':'light';"
    "r.dataset.themePref=p;"
    "})();"
    "</script>\n"
    '<link rel="stylesheet" href="./theme.css">\n'
    '<script src="./theme.js" defer></script>'
)

THEME_SWITCHER_HTML = (
    '<div class="theme-switcher" role="group" aria-label="主题模式" data-pagefind-ignore>'
    '<button type="button" class="theme-btn" data-theme-option="auto" aria-pressed="false" title="跟随系统主题">自动</button>'
    '<button type="button" class="theme-btn" data-theme-option="light" aria-pressed="false" title="浅色模式">浅色</button>'
    '<button type="button" class="theme-btn" data-theme-option="dark" aria-pressed="false" title="深色模式">深色</button>'
    "</div>"
)


def render_theme_css() -> str:
    return """/* Shared Light & Dark Theme Styles for ZhiHuArchive */
.top-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
    margin: 0.75em 0;
}
.top-bar-link {
    margin: 0;
}
.index-header {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px 16px;
}
.index-header h1 {
    margin-top: 0;
    flex: 1 1 320px;
}
.theme-switcher {
    display: inline-flex;
    align-items: center;
    padding: 2px;
    border: 1px solid #d1d5db;
    border-radius: 999px;
    background: #f3f4f6;
    gap: 2px;
    flex-shrink: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}
.theme-btn {
    padding: 4px 10px;
    border: none;
    border-radius: 999px;
    background: transparent;
    color: #4b5563;
    font-size: 13px;
    line-height: 1.4;
    cursor: pointer;
    transition: background-color 0.15s ease, color 0.15s ease;
}
.theme-btn:hover {
    color: #111827;
}
.theme-btn.active {
    background: #ffffff;
    color: #1d4ed8;
    font-weight: 600;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
}
.archive-lock-notice {
    margin: 1.25em 0;
    padding: 0.75em 1em;
    border-left: 4px solid #2563eb;
    background: #eff6ff;
    color: #1e3a5f;
}
.archive-lock-notice p {
    margin: 0;
}

/* Dark Theme */
html[data-theme="dark"] {
    color-scheme: dark;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --subtle: #64748b;
    --line: #334155;
    --soft: #1e293b;
    --surface: #0f172a;
    --accent: #60a5fa;
    --accent-strong: #93c5fd;
    background-color: #0f172a;
}

html[data-theme="dark"] body {
    background-color: #0f172a;
    color: #e2e8f0;
}

html[data-theme="dark"] a {
    color: #60a5fa;
    border-bottom-color: rgba(96, 165, 250, 0.35);
}
html[data-theme="dark"] a:hover,
html[data-theme="dark"] a:focus-visible {
    color: #93c5fd;
    border-bottom-color: rgba(147, 197, 253, 0.7);
    background-color: rgba(96, 165, 250, 0.14);
}
html[data-theme="dark"] a:focus-visible {
    box-shadow: 0 0 0 2px rgba(96, 165, 250, 0.35);
}
html[data-theme="dark"] a[data-draft-type="link-card"] {
    text-decoration-color: rgba(96, 165, 250, 0.45);
    background: none;
}

/* Theme switcher in dark mode */
html[data-theme="dark"] .theme-switcher {
    border-color: #334155;
    background: #1e293b;
}
html[data-theme="dark"] .theme-btn {
    color: #94a3b8;
}
html[data-theme="dark"] .theme-btn:hover {
    color: #f8fafc;
}
html[data-theme="dark"] .theme-btn.active {
    background: #334155;
    color: #93c5fd;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
}

/* Shared status highlights */
html[data-theme="dark"] .locked {
    background-color: rgba(59, 130, 246, 0.24);
    border-bottom-color: rgba(96, 165, 250, 0.65);
    color: #bfdbfe;
}
html[data-theme="dark"] .censored {
    background-color: rgba(234, 179, 8, 0.24);
    border-bottom-color: rgba(250, 204, 21, 0.65);
    color: #fef08a;
}
html[data-theme="dark"] .restored {
    background-color: rgba(249, 115, 22, 0.26);
    border-bottom-color: rgba(251, 146, 60, 0.7);
    color: #fed7aa;
}

/* Index page dark overrides */
html[data-theme="dark"] .votes,
html[data-theme="dark"] .created_time,
html[data-theme="dark"] .search-label,
html[data-theme="dark"] .search-helper,
html[data-theme="dark"] .search-meta,
html[data-theme="dark"] .search-result-excerpt,
html[data-theme="dark"] .sort-controls {
    color: #94a3b8;
}
html[data-theme="dark"] .search-helper strong {
    color: #e2e8f0;
}
html[data-theme="dark"] .search-input {
    background: #1e293b;
    border-color: #334155;
    color: #f1f5f9;
}
html[data-theme="dark"] .search-input::placeholder {
    color: #64748b;
}
html[data-theme="dark"] .search-input:focus {
    border-color: #60a5fa;
    box-shadow: 0 0 0 2px rgba(96, 165, 250, 0.25);
}
html[data-theme="dark"] .search-result {
    border-bottom-color: #1e293b;
}
html[data-theme="dark"] .search-more {
    background: #1e293b;
    border-color: #334155;
    color: #e2e8f0;
}
html[data-theme="dark"] .search-more:hover {
    background: #334155;
    border-color: #475569;
}
html[data-theme="dark"] .tab-button {
    background: #1e293b;
    color: #cbd5e1;
}
html[data-theme="dark"] .tab-button.active {
    background: #2563eb;
    color: #ffffff;
}
html[data-theme="dark"] .sort-btn {
    background: #1e293b;
    border-color: #334155;
    color: #cbd5e1;
}
html[data-theme="dark"] .sort-btn:hover {
    border-color: #60a5fa;
    color: #93c5fd;
    background: rgba(59, 130, 246, 0.16);
}
html[data-theme="dark"] .sort-btn.active {
    background: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}
html[data-theme="dark"] .sort-divider {
    background: #334155;
}
html[data-theme="dark"] .sort-dir-btn {
    background: #1e293b;
    border-color: #475569;
    color: #e2e8f0;
}
html[data-theme="dark"] .sort-dir-btn:hover {
    background: #334155;
    border-color: #64748b;
    color: #ffffff;
}

/* On This Day page dark overrides */
html[data-theme="dark"] .date-select,
html[data-theme="dark"] .sort-select,
html[data-theme="dark"] .btn,
html[data-theme="dark"] .pill {
    background: #0f172a;
    border-color: #334155;
    color: #e2e8f0;
}
html[data-theme="dark"] .btn:hover,
html[data-theme="dark"] .pill:hover {
    border-color: #60a5fa;
    background: rgba(59, 130, 246, 0.16);
    color: #93c5fd;
}
html[data-theme="dark"] .btn-primary,
html[data-theme="dark"] .pill.active {
    background: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}
html[data-theme="dark"] .btn-primary:hover {
    background: #1d4ed8;
    border-color: #1d4ed8;
    color: #ffffff;
}
html[data-theme="dark"] .summary-bar {
    color: #cbd5e1;
}
html[data-theme="dark"] .item-card {
    border-bottom-color: #1e293b;
}
html[data-theme="dark"] .item-meta .sep {
    color: #475569;
}
html[data-theme="dark"] .badge-article {
    background: rgba(59, 130, 246, 0.18);
    color: #93c5fd;
    border-color: rgba(96, 165, 250, 0.4);
}
html[data-theme="dark"] .badge-answer {
    background: rgba(34, 197, 94, 0.18);
    color: #86efac;
    border-color: rgba(74, 222, 128, 0.35);
}
html[data-theme="dark"] .state-box {
    border-color: #334155;
}
html[data-theme="dark"] .state-box code {
    background: #0f172a;
    color: #e2e8f0;
}

/* Article & Answer pages (yue.css overrides) */
html[data-theme="dark"] .yue,
html[data-theme="dark"] .yue p,
html[data-theme="dark"] .yue li,
html[data-theme="dark"] .yue dd,
html[data-theme="dark"] .yue dt {
    color: #e2e8f0;
}
html[data-theme="dark"] .yue h1,
html[data-theme="dark"] .yue h2,
html[data-theme="dark"] .yue h3,
html[data-theme="dark"] .yue h4,
html[data-theme="dark"] .yue h5,
html[data-theme="dark"] .yue h6,
html[data-theme="dark"] .yue strong,
html[data-theme="dark"] .yue b {
    color: #f8fafc;
}
html[data-theme="dark"] .yue h1 a,
html[data-theme="dark"] .yue h2 a {
    color: #93c5fd;
}
html[data-theme="dark"] .yue blockquote {
    color: #cbd5e1;
    border-left-color: #475569;
}
html[data-theme="dark"] .yue code {
    background-color: #1e293b;
    color: #f1f5f9;
}
html[data-theme="dark"] .yue pre {
    background-color: #1e293b;
    color: #f1f5f9;
    border: 1px solid #334155;
}
html[data-theme="dark"] .yue pre code {
    background-color: transparent;
}
html[data-theme="dark"] .yue hr {
    border-color: #334155;
    background-color: #334155;
}
html[data-theme="dark"] .yue table,
html[data-theme="dark"] .yue th,
html[data-theme="dark"] .yue td {
    border-color: #334155;
}
html[data-theme="dark"] .yue th {
    background-color: #1e293b;
    color: #f8fafc;
}
html[data-theme="dark"] .yue tr:nth-child(2n) {
    background-color: rgba(30, 41, 59, 0.45);
}
html[data-theme="dark"] .yue figcaption {
    color: #94a3b8;
}
html[data-theme="dark"] .column {
    border-color: #475569 !important;
    background-color: #1e293b;
}
html[data-theme="dark"] .archive-lock-notice {
    border-left-color: #60a5fa;
    background: rgba(59, 130, 246, 0.14);
    color: #bfdbfe;
}
html[data-theme="dark"] .archive-restoration-notice {
    border-left-color: #fb923c;
    background: rgba(249, 115, 22, 0.14);
    color: #fed7aa;
}
html[data-theme="dark"] .archive-restored-content {
    border-left-color: #fb923c;
    background: rgba(249, 115, 22, 0.12);
}
html[data-theme="dark"] .question-detail-box {
    background: #1e293b;
    border-left-color: #64748b;
    color: #e2e8f0;
}
html[data-theme="dark"] .question-detail-body.is-collapsed::after {
    background: linear-gradient(to bottom, rgba(30, 41, 59, 0), #1e293b);
}
html[data-theme="dark"] .question-detail-toggle {
    background: #0f172a;
    border-color: #475569;
    color: #60a5fa;
}
html[data-theme="dark"] .question-detail-toggle:hover {
    background: rgba(59, 130, 246, 0.18);
    border-color: #60a5fa;
    color: #93c5fd;
}

/* Invert black-ink Zhihu math equations in dark mode */
html[data-theme="dark"] img[eeimg],
html[data-theme="dark"] img.ztext-math,
html[data-theme="dark"] img[src*="zhihu.com/equation"] {
    filter: invert(0.92) hue-rotate(180deg);
}
"""


def render_theme_js() -> str:
    return f"""(function () {{
    const STORAGE_KEY = "{THEME_STORAGE_KEY}";
    const VALID_PREFS = new Set(["auto", "light", "dark"]);
    const mediaQuery = window.matchMedia
        ? window.matchMedia("(prefers-color-scheme: dark)")
        : null;

    const getStoredPref = () => {{
        try {{
            const value = localStorage.getItem(STORAGE_KEY);
            if (VALID_PREFS.has(value)) {{
                return value;
            }}
        }} catch (error) {{
            // Ignore storage access errors in restricted contexts.
        }}
        return "auto";
    }};

    const savePref = (pref) => {{
        try {{
            localStorage.setItem(STORAGE_KEY, pref);
        }} catch (error) {{
            // Ignore storage access errors.
        }}
    }};

    const resolveTheme = (pref) => {{
        if (pref === "dark" || pref === "light") {{
            return pref;
        }}
        return mediaQuery && mediaQuery.matches ? "dark" : "light";
    }};

    const syncGiscusTheme = (resolvedTheme) => {{
        const giscusTheme = resolvedTheme === "dark" ? "dark" : "light";
        const iframe = document.querySelector("iframe.giscus-frame");
        if (iframe && iframe.contentWindow) {{
            iframe.contentWindow.postMessage(
                {{ giscus: {{ setConfig: {{ theme: giscusTheme }} }} }},
                "https://giscus.app"
            );
            return true;
        }}
        return false;
    }};

    const updateButtons = (pref) => {{
        document.querySelectorAll("[data-theme-option]").forEach((btn) => {{
            const isActive = btn.dataset.themeOption === pref;
            btn.classList.toggle("active", isActive);
            btn.setAttribute("aria-pressed", isActive ? "true" : "false");
        }});
    }};

    const applyTheme = (pref) => {{
        const safePref = VALID_PREFS.has(pref) ? pref : "auto";
        const resolved = resolveTheme(safePref);
        document.documentElement.dataset.theme = resolved;
        document.documentElement.dataset.themePref = safePref;
        updateButtons(safePref);
        syncGiscusTheme(resolved);
    }};

    const bindSwitcher = () => {{
        document.querySelectorAll("[data-theme-option]").forEach((btn) => {{
            btn.addEventListener("click", () => {{
                const nextPref = btn.dataset.themeOption;
                if (!VALID_PREFS.has(nextPref)) return;
                savePref(nextPref);
                applyTheme(nextPref);
            }});
        }});
    }};

    const observeGiscus = () => {{
        if (!document.querySelector('script[src*="giscus.app/client.js"]')) {{
            return;
        }}
        const observer = new MutationObserver(() => {{
            const iframe = document.querySelector("iframe.giscus-frame");
            if (!iframe) return;
            iframe.addEventListener("load", () => {{
                syncGiscusTheme(document.documentElement.dataset.theme || "light");
            }});
            syncGiscusTheme(document.documentElement.dataset.theme || "light");
            observer.disconnect();
        }});
        observer.observe(document.body, {{ childList: true, subtree: true }});
    }};

    if (mediaQuery) {{
        const handleSystemChange = () => {{
            if (getStoredPref() === "auto") {{
                applyTheme("auto");
            }}
        }};
        if (mediaQuery.addEventListener) {{
            mediaQuery.addEventListener("change", handleSystemChange);
        }} else if (mediaQuery.addListener) {{
            mediaQuery.addListener(handleSystemChange);
        }}
    }}

    window.addEventListener("storage", (event) => {{
        if (event.key === STORAGE_KEY) {{
            applyTheme(getStoredPref());
        }}
    }});

    bindSwitcher();
    applyTheme(getStoredPref());
    observeGiscus();
}})();
"""


def write_theme_assets(output_dir: Path | str = Path("html")) -> None:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    (out_path / "theme.css").write_text(render_theme_css(), encoding="utf-8")
    (out_path / "theme.js").write_text(render_theme_js(), encoding="utf-8")
