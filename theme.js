(function () {
    const STORAGE_KEY = "zhihu-archive-theme";
    const VALID_PREFS = new Set(["auto", "light", "dark"]);
    const mediaQuery = window.matchMedia
        ? window.matchMedia("(prefers-color-scheme: dark)")
        : null;

    const getStoredPref = () => {
        try {
            const value = localStorage.getItem(STORAGE_KEY);
            if (VALID_PREFS.has(value)) {
                return value;
            }
        } catch (error) {
            // Ignore storage access errors in restricted contexts.
        }
        return "auto";
    };

    const savePref = (pref) => {
        try {
            localStorage.setItem(STORAGE_KEY, pref);
        } catch (error) {
            // Ignore storage access errors.
        }
    };

    const resolveTheme = (pref) => {
        if (pref === "dark" || pref === "light") {
            return pref;
        }
        return mediaQuery && mediaQuery.matches ? "dark" : "light";
    };

    const syncGiscusTheme = (resolvedTheme) => {
        const giscusTheme = resolvedTheme === "dark" ? "dark" : "light";
        const iframe = document.querySelector("iframe.giscus-frame");
        if (iframe && iframe.contentWindow) {
            iframe.contentWindow.postMessage(
                { giscus: { setConfig: { theme: giscusTheme } } },
                "https://giscus.app"
            );
            return true;
        }
        return false;
    };

    const updateButtons = (pref) => {
        document.querySelectorAll("[data-theme-option]").forEach((btn) => {
            const isActive = btn.dataset.themeOption === pref;
            btn.classList.toggle("active", isActive);
            btn.setAttribute("aria-pressed", isActive ? "true" : "false");
        });
    };

    const applyTheme = (pref) => {
        const safePref = VALID_PREFS.has(pref) ? pref : "auto";
        const resolved = resolveTheme(safePref);
        document.documentElement.dataset.theme = resolved;
        document.documentElement.dataset.themePref = safePref;
        updateButtons(safePref);
        syncGiscusTheme(resolved);
    };

    const bindSwitcher = () => {
        document.querySelectorAll("[data-theme-option]").forEach((btn) => {
            btn.addEventListener("click", () => {
                const nextPref = btn.dataset.themeOption;
                if (!VALID_PREFS.has(nextPref)) return;
                savePref(nextPref);
                applyTheme(nextPref);
            });
        });
    };

    const observeGiscus = () => {
        if (!document.querySelector('script[src*="giscus.app/client.js"]')) {
            return;
        }
        const observer = new MutationObserver(() => {
            const iframe = document.querySelector("iframe.giscus-frame");
            if (!iframe) return;
            iframe.addEventListener("load", () => {
                syncGiscusTheme(document.documentElement.dataset.theme || "light");
            });
            syncGiscusTheme(document.documentElement.dataset.theme || "light");
            observer.disconnect();
        });
        observer.observe(document.body, { childList: true, subtree: true });
    };

    if (mediaQuery) {
        const handleSystemChange = () => {
            if (getStoredPref() === "auto") {
                applyTheme("auto");
            }
        };
        if (mediaQuery.addEventListener) {
            mediaQuery.addEventListener("change", handleSystemChange);
        } else if (mediaQuery.addListener) {
            mediaQuery.addListener(handleSystemChange);
        }
    }

    window.addEventListener("storage", (event) => {
        if (event.key === STORAGE_KEY) {
            applyTheme(getStoredPref());
        }
    });

    bindSwitcher();
    applyTheme(getStoredPref());
    observeGiscus();
})();
