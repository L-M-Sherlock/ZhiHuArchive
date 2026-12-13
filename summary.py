import json
import re
import shutil
from pathlib import Path
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from on_this_day import generate_on_this_day
from references import write_reference_assets
from theme import THEME_HEAD_SNIPPET, THEME_SWITCHER_HTML, write_theme_assets

BASE_URL = "https://l-m-sherlock.github.io/ZhiHuArchive"

# Load censorship data
with open("censorship.json", "r", encoding="utf-8") as f:
    censorship_data = json.load(f)

with open("restorations.json", "r", encoding="utf-8") as f:
    restorations_data = json.load(f)

with open("question_locks.json", "r", encoding="utf-8") as f:
    locked_questions = set(json.load(f))

with open("favorite_counts.json", "r", encoding="utf-8") as f:
    favorite_counts = {path: count for path, (_, count) in json.load(f).items()}

# Collect all articles
articles = []
for file in Path("article").glob("*.json"):
    with open(file, "r", encoding="utf-8") as f:
        data = json.load(f)
        data["file_stem"] = file.stem
        data["favorite_count"] = favorite_counts.get(
            f"/p/{file.stem}", data.get("favlists_count")
        )
        articles.append(data)

# Collect all answers
answers = []
for file in Path("answer").glob("*.json"):
    with open(file, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
            data["file_stem"] = file.stem
            if "error" in data:
                print(data["error"], file.stem)
                continue
            data["favorite_count"] = favorite_counts.get(f"/answer/{file.stem}")
            answers.append(data)
        except json.JSONDecodeError:
            print(file.stem, "is not a valid json file")

# Preserve vote order for search and use it to break favorite-count ties.
articles.sort(key=lambda x: x["voteup_count"], reverse=True)
answers.sort(key=lambda x: x["voteup_count"], reverse=True)


def favorite_sort_key(item: dict) -> int:
    count = item["favorite_count"]
    return count if count is not None else -1


def favorite_label(count: int | None) -> str:
    return f"{count} 收藏" if count is not None else "收藏数未知"


def html_to_text(value: str) -> str:
    if not value:
        return ""
    text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text)


def build_search_index(articles: list, answers: list) -> list:
    docs = []
    for article in articles:
        docs.append(
            {
                "id": f"article-{article['file_stem']}",
                "url": f"./{article['file_stem']}.html",
                "title": article.get("title", ""),
                "excerpt": html_to_text(article.get("excerpt", "")),
                "content": html_to_text(article.get("content", "")),
                "image": article.get("image_url", ""),
                "created": article.get("created", 0),
                "type": "article",
            }
        )
    for answer in answers:
        question = answer.get("question", {})
        question_title = question.get("title", "Untitled")
        question_detail = html_to_text(question.get("detail", ""))
        content_text = html_to_text(answer.get("content", ""))
        docs.append(
            {
                "id": f"answer-{answer['file_stem']}",
                "url": f"./{answer['file_stem']}.html",
                "title": question_title,
                "excerpt": html_to_text(answer.get("excerpt", "")),
                "content": f"{question_detail} {content_text}".strip(),
                "image": "",
                "created": answer.get("created_time", 0),
                "type": "answer",
            }
        )
    return docs


search_script = """<script type="module">
    const input = document.getElementById("search-input");
    const metaEl = document.getElementById("search-meta");
    const resultsEl = document.getElementById("search-results");
    const moreButton = document.getElementById("search-more");

    const hasCJK = (text) => /[\\u3040-\\u30ff\\u3400-\\u9fff\\uf900-\\ufaff]/.test(text);

    const getBasePath = () => {
        const url = new URL(window.location.href);
        let basePath = url.pathname;
        if (!basePath.endsWith("/")) {
            basePath = basePath.substring(0, basePath.lastIndexOf("/") + 1);
        }
        return basePath;
    };

    const basePath = getBasePath();
    const indexUrl = basePath + "search-index.json";
    const segmentitScript = basePath + "segmentit.js";

    let segmenter = null;
    let segmenterPromise = null;
    let indexData = null;
    let indexPromise = null;
    let lastResults = [];
    let lastRendered = 0;
    let lastSearchToken = 0;
    const pageSize = 10;
    const maxResults = 200;
    const minCjkLength = 2;

    const shouldSegment = (term) =>
        hasCJK(term) && !/\\s/.test(term) && term.trim().length >= minCjkLength;

    const initSegmenter = () => {
        const lib = window.segmentit || window.Segmentit;
        if (!lib) {
            return null;
        }
        const Segment = lib.Segment || (lib.default && lib.default.Segment);
        const useDefault = lib.useDefault || (lib.default && lib.default.useDefault);
        if (!Segment || !useDefault) {
            return null;
        }
        return useDefault(new Segment());
    };

    const loadSegmenter = () =>
        new Promise((resolve) => {
            const existing = initSegmenter();
            if (existing) {
                resolve(existing);
                return;
            }
            const script = document.createElement("script");
            script.src = segmentitScript;
            script.async = true;
            script.onload = () => resolve(initSegmenter());
            script.onerror = () => resolve(null);
            document.head.appendChild(script);
        });

    const ensureSegmenter = (term) => {
        if (!shouldSegment(term)) {
            return null;
        }
        if (segmenter) {
            return Promise.resolve(segmenter);
        }
        if (!segmenterPromise) {
            segmenterPromise = loadSegmenter().then((loaded) => {
                segmenter = loaded;
                return loaded;
            });
        }
        return segmenterPromise;
    };

    const segmentText = (text) => {
        if (!segmenter) {
            return [];
        }
        try {
            return segmenter
                .doSegment(text)
                .map((token) => token.w || token.word || "")
                .filter((token) => token && token.trim());
        } catch (error) {
            return [];
        }
    };

    const ensureIndex = () => {
        if (indexData) {
            return Promise.resolve(indexData);
        }
        if (!indexPromise) {
            indexPromise = fetch(indexUrl)
                .then((response) => response.json())
                .then((data) => {
                    indexData = data.map((doc) => {
                        const title = doc.title || "";
                        const excerpt = doc.excerpt || "";
                        const content = doc.content || "";
                        return {
                            ...doc,
                            titleLower: title.toLowerCase(),
                            searchText: (title + " " + excerpt + " " + content).toLowerCase(),
                        };
                    });
                    return indexData;
                });
        }
        return indexPromise;
    };

    const escapeRegExp = (value) => value.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\$&");
    const escapeHtml = (value) =>
        value
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");

    const buildQuery = (term) => {
        const trimmed = term.trim();
        const lower = trimmed.toLowerCase();
        const phrases = [];
        const phraseRegex = /"([^"]+)"/g;
        let remaining = trimmed;
        let match;
        while ((match = phraseRegex.exec(trimmed)) !== null) {
            if (match[1]) {
                phrases.push(match[1]);
            }
        }
        if (phrases.length) {
            remaining = trimmed.replace(phraseRegex, " ").trim();
        }
        let tokens = remaining ? remaining.split(/\\s+/).filter(Boolean) : [];
        if (!tokens.length && shouldSegment(trimmed) && segmenter) {
            tokens = segmentText(trimmed);
        }
        if (!tokens.length && trimmed) {
            tokens = [trimmed];
        }
        const tokensLower = tokens.map((token) => token.toLowerCase());
        const phrasesLower = phrases.map((phrase) => phrase.toLowerCase());
        const highlightTerms = [...phrasesLower, ...tokensLower]
            .filter((value) => value.length > 0)
            .slice(0, 8);
        return { raw: trimmed, lower, tokens: tokensLower, phrases: phrasesLower, highlights: highlightTerms };
    };

    const matchesDoc = (doc, query) => {
        const text = doc.searchText || "";
        if (query.phrases.length && query.phrases.some((phrase) => !text.includes(phrase))) {
            return false;
        }
        if (query.tokens.length && query.tokens.some((token) => !text.includes(token))) {
            return false;
        }
        return true;
    };

    const scoreDoc = (doc, query) => {
        let score = 0;
        const title = doc.titleLower || "";
        if (query.raw && title.includes(query.lower)) {
            score += 100;
        }
        query.phrases.forEach((phrase) => {
            if (title.includes(phrase)) {
                score += 60;
            } else if (doc.searchText.includes(phrase)) {
                score += 20;
            }
        });
        query.tokens.forEach((token) => {
            if (!token) {
                return;
            }
            if (title.includes(token)) {
                score += 20;
            } else if (doc.searchText.includes(token)) {
                score += 4;
            }
        });
        return score;
    };

    const highlightText = (text, terms) => {
        if (!terms.length) {
            return escapeHtml(text);
        }
        const pattern = [...terms]
            .filter(Boolean)
            .sort((a, b) => b.length - a.length)
            .map(escapeRegExp)
            .join("|");
        if (!pattern) {
            return escapeHtml(text);
        }

        const regex = new RegExp(pattern, "gi");
        let output = "";
        let lastIndex = 0;
        text.replace(regex, (match, offset) => {
            output += escapeHtml(text.slice(lastIndex, offset));
            output += `<mark>${escapeHtml(match)}</mark>`;
            lastIndex = offset + match.length;
            return match;
        });
        return output + escapeHtml(text.slice(lastIndex));
    };

    const getSnippetBounds = (sourceLength, matchIndex, matchLength, maxLength) => {
        const visibleMatchLength = Math.min(matchLength, maxLength);
        const contextBefore = Math.floor((maxLength - visibleMatchLength) / 2);
        const latestStart = Math.max(0, sourceLength - maxLength);
        const start = Math.min(Math.max(0, matchIndex - contextBefore), latestStart);
        return { start, end: Math.min(sourceLength, start + maxLength) };
    };

    const findBestSnippetMatch = (source, terms, maxLength) => {
        const lowerSource = source.toLowerCase();
        let bestMatch = null;

        terms.forEach((term) => {
            let matchIndex = lowerSource.indexOf(term);
            while (matchIndex !== -1) {
                const { start, end } = getSnippetBounds(source.length, matchIndex, term.length, maxLength);
                const snippetWindow = lowerSource.slice(start, end);
                const matchedTermCount = terms.filter((candidate) => snippetWindow.includes(candidate)).length;

                if (!bestMatch || matchedTermCount > bestMatch.matchedTermCount) {
                    bestMatch = { source, start, end, matchedTermCount };
                }
                matchIndex = lowerSource.indexOf(term, matchIndex + term.length);
            }
        });

        return bestMatch;
    };

    const truncateSnippet = (text, maxLength) =>
        text.length > maxLength ? text.slice(0, maxLength) + "..." : text;

    const buildSnippet = (doc, query, maxLength = 220) => {
        const queryTerms = [...query.phrases, ...query.tokens];
        const nonEmptyTerms = queryTerms.filter((term) => term.length > 0);
        const terms = [...new Set(nonEmptyTerms)];
        const sources = [doc.content || "", doc.excerpt || ""].filter((source) => source.length > 0);
        let bestMatch = null;

        sources.forEach((source) => {
            const candidate = findBestSnippetMatch(source, terms, maxLength);
            if (candidate && (!bestMatch || candidate.matchedTermCount > bestMatch.matchedTermCount)) {
                bestMatch = candidate;
            }
        });

        if (!bestMatch) {
            return truncateSnippet(doc.excerpt || doc.content || "", maxLength);
        }

        const prefix = bestMatch.start > 0 ? "..." : "";
        const suffix = bestMatch.end < bestMatch.source.length ? "..." : "";
        return prefix + bestMatch.source.slice(bestMatch.start, bestMatch.end) + suffix;
    };

    const clearResults = () => {
        resultsEl.innerHTML = "";
        metaEl.textContent = "";
        moreButton.style.display = "none";
        lastResults = [];
        lastRendered = 0;
    };

    const renderBatch = () => {
        const slice = lastResults.slice(lastRendered, lastRendered + pageSize);
        slice.forEach((item) => {
            const doc = item.doc;
            const li = document.createElement("li");
            li.className = "search-result";
            const title = doc.title || doc.url || "未命名";
            const highlightedTitle = highlightText(title, item.highlights);
            const thumb = doc.image
                ? `<div class="search-result-thumb"><img src="${doc.image}" alt="${escapeHtml(title)}"></div>`
                : "";
            const snippet = buildSnippet(doc, item.query);
            const highlightedSnippet = highlightText(snippet, item.highlights);
            li.innerHTML = `${thumb}<div class="search-result-body">
                <p class="search-result-title"><a href="${doc.url}" target="_blank" rel="noopener noreferrer">${highlightedTitle}</a></p>
                <p class="search-result-excerpt">${highlightedSnippet}</p>
            </div>`;
            resultsEl.appendChild(li);
        });
        lastRendered += slice.length;
        if (lastRendered >= lastResults.length) {
            moreButton.style.display = "none";
        } else {
            moreButton.style.display = "inline-flex";
        }
    };

    const searchAndRender = async (term) => {
        const token = ++lastSearchToken;
        const trimmed = term.trim();
        if (!trimmed) {
            clearResults();
            return;
        }
        metaEl.textContent = "正在加载索引…";
        const docs = await ensureIndex();
        if (token !== lastSearchToken) {
            return;
        }
        const segmentPromise = ensureSegmenter(trimmed);
        const query = buildQuery(trimmed);

        const matches = [];
        for (const doc of docs) {
            if (matchesDoc(doc, query)) {
                matches.push({ doc, score: scoreDoc(doc, query), highlights: query.highlights, query });
            }
        }
        matches.sort((a, b) => (b.score - a.score) || (b.doc.created - a.doc.created));
        lastResults = matches.slice(0, maxResults);
        lastRendered = 0;
        resultsEl.innerHTML = "";

        if (!lastResults.length) {
            metaEl.textContent = `没有找到与“${trimmed}”相关的结果`;
            moreButton.style.display = "none";
        } else {
            metaEl.textContent = `找到 ${lastResults.length} 个与“${trimmed}”相关的结果`;
            renderBatch();
        }

        if (segmentPromise && !segmenter) {
            segmentPromise.then((loaded) => {
                if (!loaded) {
                    return;
                }
                if (token !== lastSearchToken) {
                    return;
                }
                if (input.value.trim() === trimmed) {
                    searchAndRender(trimmed);
                }
            });
        }
    };

    const debounce = (fn, delay = 300) => {
        let timer;
        return (...args) => {
            clearTimeout(timer);
            timer = setTimeout(() => fn(...args), delay);
        };
    };

    const init = () => {
        input.addEventListener("input", debounce((event) => {
            searchAndRender(event.target.value);
        }));
        moreButton.addEventListener("click", renderBatch);
    };

    init();
</script>
"""

# Generate HTML content with tabs
html_content = (
    """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Thoughts Memo 和 Jarrett Ye 的知乎备份</title>
    <meta property="og:type" content="website">
    <meta property="og:title" content="Thoughts Memo 和 Jarrett Ye 的知乎备份">
    <meta property="og:site_name" content="ZhiHu Archive for Thoughts Memo and Jarrett Ye">
    <meta property="og:url" content="https://l-m-sherlock.github.io/ZhiHuArchive/">
    <meta name="description" property="og:description" content="Thoughts Memo 和 Jarrett Ye 的知乎文章和回答备份目录">
    <meta name="google-site-verification" content="U7ZAFUgGNK60mmMqaRygg5vy-k8pwbPbDFXNjDCu7Xk" />
    <meta property="twitter:card" content="summary">
    <meta name="twitter:title" property="og:title" itemprop="name" content="Thoughts Memo 和 Jarrett Ye 的知乎备份">
    <meta name="twitter:description" property="og:description" itemprop="description" content="Thoughts Memo 和 Jarrett Ye 的知乎文章和回答备份目录">
    <style>
        body { max-width: 800px; margin: 0 auto; padding: 20px; }
        .item { margin: 10px 0; }
        .votes { color: #666; font-size: 0.9em; }
        .created_time { color: #999; font-size: 0.9em; }
        #search { margin: 24px 0 20px; }
        .search-label {
            display: block;
            font-size: 0.95em;
            color: #4b5563;
            margin-bottom: 6px;
        }
        .search-input {
            width: 100%;
            padding: 10px 12px;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            font-size: 16px;
            outline: none;
            box-sizing: border-box;
        }
        .search-input:focus {
            border-color: #2563eb;
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
        }
        .search-helper {
            margin-top: 6px;
            font-size: 0.85em;
            color: #6b7280;
        }
        .search-helper strong {
            color: #374151;
        }
        .search-meta {
            margin-top: 10px;
            font-size: 0.9em;
            color: #374151;
        }
        .search-results {
            list-style: none;
            padding: 0;
            margin: 12px 0 0;
        }
        .search-result {
            display: flex;
            gap: 12px;
            padding: 12px 0;
            border-bottom: 1px solid #f3f4f6;
        }
        .search-result-thumb img {
            width: 64px;
            height: 64px;
            object-fit: cover;
            border-radius: 10px;
        }
        .search-result-title {
            margin: 0 0 6px;
            font-size: 1em;
        }
        .search-result-excerpt {
            margin: 0;
            color: #4b5563;
            font-size: 0.9em;
            line-height: 1.4;
        }
        .search-more {
            margin-top: 12px;
            padding: 8px 14px;
            border: 1px solid #e5e7eb;
            border-radius: 999px;
            background: #fff;
            cursor: pointer;
            font-size: 0.9em;
        }
        .search-more:hover {
            border-color: #cbd5f5;
            background: #f8fafc;
        }
        a {
            color: #2563eb;
            text-decoration: none;
            border-bottom: 1px solid rgba(37, 99, 235, 0.3);
            border-radius: 4px;
            padding: 0 0.1em;
            transition: color 0.2s ease, border-color 0.2s ease, background-color 0.2s ease;
        }
        a:hover,
        a:focus-visible {
            color: #1d4ed8;
            border-bottom-color: rgba(29, 78, 216, 0.6);
            background-color: rgba(37, 99, 235, 0.08);
        }
        a:focus-visible {
            outline: none;
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.25);
        }
        .badge-link,
        .badge-link:hover,
        .badge-link:focus-visible {
            border: none;
            padding: 0;
            background: none;
        }
        .badge-link:focus-visible {
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.35);
            border-radius: 6px;
        }
        .locked {
            background-color: #dbeafe;
            border-bottom-color: rgba(37, 99, 235, 0.45);
            color: #1e3a5f;
        }
        .censored {
            background-color: #fef08a;
            border-bottom-color: rgba(202, 138, 4, 0.6);
            color: #1f2937;
        }
        .restored {
            background-color: #fed7aa;
            border-bottom-color: rgba(234, 88, 12, 0.65);
            color: #7c2d12;
        }

        /* Tab styles */
        .list-controls {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px 16px;
            margin: 16px 0 20px;
        }
        .tabs { margin: 0; }
        .tab-button {
            padding: 10px 20px;
            border: none;
            background: #f0f0f0;
            cursor: pointer;
            font-size: 16px;
        }
        .tab-button.active {
            background: #007bff;
            color: white;
        }
        .sort-controls {
            display: inline-flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px;
            font-size: 0.9em;
            color: #4b5563;
        }
        .sort-btn {
            padding: 5px 11px;
            border: 1px solid #d1d5db;
            border-radius: 999px;
            background: #fff;
            color: #374151;
            font-size: 0.92em;
            cursor: pointer;
            transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
        }
        .sort-btn:hover {
            border-color: #93c5fd;
            color: #1d4ed8;
            background: #eff6ff;
        }
        .sort-btn.active {
            border-color: #2563eb;
            background: #2563eb;
            color: #fff;
        }
        .sort-divider {
            width: 1px;
            height: 18px;
            background: #d1d5db;
            margin: 0 2px;
        }
        .sort-dir-btn {
            padding: 5px 10px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            background: #f1f5f9;
            color: #1f2937;
            font-size: 0.92em;
            font-weight: 500;
            cursor: pointer;
            transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
        }
        .sort-dir-btn:hover {
            border-color: #94a3b8;
            background: #e2e8f0;
            color: #111827;
        }
        .tab-content {
            display: none;
        }
        .tab-content.active {
            display: block;
        }
    </style>
    <script>
        function openTab(evt, tabName) {
            var tabContents = document.getElementsByClassName("tab-content");
            for (var i = 0; i < tabContents.length; i++) {
                tabContents[i].classList.remove("active");
            }
            var tabButtons = document.getElementsByClassName("tab-button");
            for (var i = 0; i < tabButtons.length; i++) {
                tabButtons[i].classList.remove("active");
            }
            document.getElementById(tabName).classList.add("active");
            evt.currentTarget.classList.add("active");
            if (window.syncActiveListSort) {
                window.syncActiveListSort();
            }
        }
    </script>
"""
    + f"""    {THEME_HEAD_SNIPPET}
    {write_reference_assets(Path("html"))}
</head>
<body data-pagefind-ignore="all">
    <div class="index-header">
        <h1>Thoughts Memo 和 Jarrett Ye 的知乎备份</h1>
        {THEME_SWITCHER_HTML}
    </div>
    <p>
        <a class="badge-link" href="https://github.com/L-M-Sherlock/ZhiHuArchive" target="_blank" rel="noopener noreferrer">
            <img src="https://img.shields.io/github/stars/L-M-Sherlock/ZhiHuArchive?style=social" alt="GitHub stars">
        </a>
    </p>
    <p>RSS: <a href="./feed.xml" target="_blank" rel="noopener noreferrer">Atom Feed</a></p>
    <p>译文索引：<a href="https://l-m-sherlock.github.io/tm-index/" target="_blank" rel="noopener noreferrer">译文摘要与关键词</a></p>
    <p>NotebookLM 精选笔记：<a href="https://notebooklm.google.com/notebook/dbe190a1-1122-462d-ab4f-40400d9f1d2a" target="_blank" rel="noopener noreferrer">汉化组文章合集</a></p>
    <p>历史上的今天：<a href="./on-this-day.html">查看历年今日发布的文章与回答</a></p>

    <div id="search">
        <label class="search-label" for="search-input">站内搜索</label>
        <input id="search-input" class="search-input" type="search" placeholder="搜索文章和回答..." autocapitalize="none" enterkeyhint="search">
        <div class="search-helper">提示：首次搜索会加载索引，中文搜索会加载分词库；也支持手动分词（例如：习得性 无助）。</div>
        <div id="search-meta" class="search-meta"></div>
        <ol id="search-results" class="search-results"></ol>
        <button id="search-more" class="search-more" type="button" style="display: none;">加载更多结果</button>
    </div>
    {search_script}

    <div class="list-controls">
        <div class="tabs">
            <button class="tab-button active" onclick="openTab(event, 'articles-tab')">文章 ({len(articles)})</button>
            <button class="tab-button" onclick="openTab(event, 'answers-tab')">回答 ({len(answers)})</button>
        </div>
        <div class="sort-controls" role="group" aria-label="列表排序">
            <span>排序：</span>
            <button class="sort-btn active" type="button" data-sort-by="favorites">收藏</button>
            <button class="sort-btn" type="button" data-sort-by="votes">赞同</button>
            <button class="sort-btn" type="button" data-sort-by="created">日期</button>
            <span class="sort-divider" aria-hidden="true"></span>
            <button id="sort-dir-btn" class="sort-dir-btn" type="button" aria-label="切换升序或降序">降序 ↓</button>
        </div>
    </div>

    <div id="articles-tab" class="tab-content active">
        <h2>文章</h2>
        <div id="articles-list" class="item-list">
"""
)

# Add articles
for article in sorted(articles, key=favorite_sort_key, reverse=True):
    article_path = f"/p/{article['file_stem']}"
    is_censored = censorship_data.get(article_path, False)
    restoration = restorations_data.get(article_path)
    link_classes = " ".join(
        name
        for name, enabled in (
            ("censored", is_censored),
            ("restored", restoration is not None),
        )
        if enabled
    )
    censored_text = " (censored)" if is_censored else ""
    restored_text = f" ({restoration['label']})" if restoration else ""
    fav_attr = "" if article["favorite_count"] is None else str(article["favorite_count"])
    html_content += f"""
        <div class="item" data-favorites="{fav_attr}" data-votes="{article['voteup_count']}" data-created="{int(article['created'])}">
            <a href="./{article['file_stem']}.html" class="{link_classes}" target="_blank" rel="noopener noreferrer">{article['title']}{censored_text}{restored_text}</a>
            <span class="votes">({favorite_label(article['favorite_count'])} · {article['voteup_count']} 赞同)</span>
            <span class="created_time">({datetime.fromtimestamp(article['created']).strftime('%Y-%m-%d')})</span>
        </div>
"""

html_content += """
        </div>
    </div>

    <div id="answers-tab" class="tab-content">
        <h2>回答</h2>
        <div id="answers-list" class="item-list">
"""

# Add answers
for answer in sorted(answers, key=favorite_sort_key, reverse=True):
    question_title = (
        answer["question"]["title"]
        if "question" in answer and "title" in answer["question"]
        else "Untitled"
    )
    answer_path = f"/answer/{answer['file_stem']}"
    question_id = str(answer.get("question", {}).get("id", ""))
    is_locked = question_id in locked_questions
    locked_marker = (
        ' <span title="知乎暂不支持新增和更新回答">(locked)</span>'
        if is_locked
        else ""
    )
    is_censored = censorship_data.get(answer_path, False)
    restoration = restorations_data.get(answer_path)
    link_classes = " ".join(
        name
        for name, enabled in (
            ("locked", is_locked),
            ("censored", is_censored),
            ("restored", restoration is not None),
        )
        if enabled
    )
    censored_text = " (censored)" if is_censored else ""
    restored_text = f" ({restoration['label']})" if restoration else ""

    fav_attr = "" if answer["favorite_count"] is None else str(answer["favorite_count"])
    html_content += f"""
        <div class="item" data-favorites="{fav_attr}" data-votes="{answer['voteup_count']}" data-created="{int(answer['created_time'])}">
            <a href="./{answer['file_stem']}.html" class="{link_classes}" target="_blank" rel="noopener noreferrer">{question_title}{censored_text}{restored_text}{locked_marker}</a>
            <span class="votes">({favorite_label(answer['favorite_count'])} · {answer['voteup_count']} 赞同)</span>
            <span class="created_time">({datetime.fromtimestamp(answer['created_time']).strftime('%Y-%m-%d')})</span>
        </div>
"""

html_content += """
        </div>
    </div>
    <script>
        (function () {
            const sortButtons = Array.from(document.querySelectorAll(".sort-btn"));
            const dirButton = document.getElementById("sort-dir-btn");
            const lists = {
                "articles-tab": { el: document.getElementById("articles-list"), items: null, appliedKey: "favorites:desc" },
                "answers-tab": { el: document.getElementById("answers-list"), items: null, appliedKey: "favorites:desc" },
            };

            const state = {
                sortBy: "favorites",
                order: "desc",
            };

            const parseItems = (entry) => {
                if (entry.items) return entry.items;
                entry.items = Array.from(entry.el.children).map((el, idx) => {
                    const favRaw = el.dataset.favorites;
                    const hasFavorites = favRaw !== undefined && favRaw !== "";
                    return {
                        el,
                        idx,
                        hasFavorites,
                        favorites: hasFavorites ? Number(favRaw) : -1,
                        votes: Number(el.dataset.votes || 0),
                        created: Number(el.dataset.created || 0),
                    };
                });
                return entry.items;
            };

            const compareItems = (a, b, sortBy, order) => {
                const factor = order === "asc" ? 1 : -1;
                if (sortBy === "favorites") {
                    if (a.hasFavorites !== b.hasFavorites) {
                        return a.hasFavorites ? -1 : 1;
                    }
                    if (a.favorites !== b.favorites) {
                        return (a.favorites - b.favorites) * factor;
                    }
                    if (a.votes !== b.votes) {
                        return (a.votes - b.votes) * factor;
                    }
                    return b.created - a.created;
                }
                if (sortBy === "votes") {
                    if (a.votes !== b.votes) {
                        return (a.votes - b.votes) * factor;
                    }
                    if (a.favorites !== b.favorites) {
                        return b.favorites - a.favorites;
                    }
                    return b.created - a.created;
                }
                if (a.created !== b.created) {
                    return (a.created - b.created) * factor;
                }
                return b.votes - a.votes;
            };

            const applySortToTab = (tabId) => {
                const entry = lists[tabId];
                if (!entry || !entry.el) return;
                const key = state.sortBy + ":" + state.order;
                if (entry.appliedKey === key) return;
                const items = parseItems(entry);
                items.sort((a, b) => compareItems(a, b, state.sortBy, state.order));
                const frag = document.createDocumentFragment();
                for (let i = 0; i < items.length; i += 1) {
                    frag.appendChild(items[i].el);
                }
                entry.el.appendChild(frag);
                entry.appliedKey = key;
            };

            const getActiveTabId = () => {
                const active = document.querySelector(".tab-content.active");
                return active ? active.id : "articles-tab";
            };

            const updateUI = () => {
                sortButtons.forEach((btn) => {
                    btn.classList.toggle("active", btn.dataset.sortBy === state.sortBy);
                });
                dirButton.textContent = state.order === "desc" ? "降序 ↓" : "升序 ↑";
            };

            const syncActiveListSort = () => {
                applySortToTab(getActiveTabId());
            };
            window.syncActiveListSort = syncActiveListSort;

            sortButtons.forEach((btn) => {
                btn.addEventListener("click", () => {
                    const nextSort = btn.dataset.sortBy;
                    if (state.sortBy === nextSort) {
                        state.order = state.order === "desc" ? "asc" : "desc";
                    } else {
                        state.sortBy = nextSort;
                    }
                    updateUI();
                    syncActiveListSort();
                });
            });

            dirButton.addEventListener("click", () => {
                state.order = state.order === "desc" ? "asc" : "desc";
                updateUI();
                syncActiveListSort();
            });

            updateUI();
        })();
    </script>
</body>
</html>
"""

# Write the HTML file
Path("html").mkdir(exist_ok=True)
asset_src = Path("assets") / "segmentit.js"
asset_dst = Path("html") / "segmentit.js"
if asset_src.exists():
    shutil.copyfile(asset_src, asset_dst)

with open("./html/index.html", "w", encoding="utf-8") as f:
    f.write(html_content)

write_theme_assets(Path("html"))

generate_on_this_day(
    articles=articles,
    answers=answers,
    censorship_data=censorship_data,
    restorations_data=restorations_data,
    locked_questions=locked_questions,
    output_dir=Path("html"),
    base_url=BASE_URL,
)

search_docs = build_search_index(articles, answers)
with open("./html/search-index.json", "w", encoding="utf-8") as f:
    json.dump(search_docs, f, ensure_ascii=False)


def sitemap_date(timestamp: int | float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")


def generate_sitemap(articles, answers):
    """Generate sitemap.xml file"""
    content_timestamps = [
        article.get("updated") or article["created"] for article in articles
    ] + [answer.get("updated_time") or answer["created_time"] for answer in answers]
    index_lastmod = sitemap_date(max(content_timestamps))

    sitemap_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    sitemap_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'

    # Add index page
    sitemap_content += f"""  <url>
    <loc>{BASE_URL}/</loc>
    <lastmod>{index_lastmod}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>1.0</priority>
  </url>\n"""

    # Add On This Day page
    sitemap_content += f"""  <url>
    <loc>{BASE_URL}/on-this-day.html</loc>
    <lastmod>{index_lastmod}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>\n"""

    # Add articles
    for article in articles:
        lastmod = sitemap_date(article.get("updated") or article["created"])
        sitemap_content += f"""  <url>
    <loc>{BASE_URL}/{article['file_stem']}.html</loc>
    <lastmod>{lastmod}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>\n"""

    # Add answers
    for answer in answers:
        lastmod = sitemap_date(
            answer.get("updated_time") or answer["created_time"]
        )
        sitemap_content += f"""  <url>
    <loc>{BASE_URL}/{answer['file_stem']}.html</loc>
    <lastmod>{lastmod}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>\n"""

    sitemap_content += "</urlset>"

    # Write sitemap file
    with open("./html/sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap_content)


# Add after writing index.html
generate_sitemap(articles, answers)
