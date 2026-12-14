// Inlined by summary.py, so the document offsets and search code update together.
const search = document.getElementById("search");
const input = document.getElementById("search-input");
const metaEl = document.getElementById("search-meta");
const resultsEl = document.getElementById("search-results");
const moreButton = document.getElementById("search-more");
const {version, shardBits} = search.dataset;
const batchSize = 6;
const pageSize = 10;
const maxResults = 200;
let documents;
let lastResults = [];
let lastRendered = 0;
let requestId = 0;
let debounce;

function catalog() {
    // Sorting the visible lists must not change the IDs used by the index.
    if (!documents) {
        documents = Array.from(document.querySelectorAll(".item-list [data-start]"), row => {
            const link = row.querySelector("a");
            const title = link.firstElementChild.textContent;
            return {
                start: Number(row.dataset.start),
                created: Number(row.dataset.created),
                url: link.getAttribute("href"),
                title,
                titleLower: title.toLowerCase(),
            };
        }).sort((a, b) => a.start - b.start);
    }
    return documents;
}

// A bounded cache shares in-flight requests. Evict failures so a retry can recover.
function cachedLoader(limit, load) {
    const entries = new Map();
    return key => {
        let pending = entries.get(key);
        if (pending) {
            entries.delete(key);
        } else {
            pending = load(key);
            pending.catch(() => {
                if (entries.get(key) === pending) entries.delete(key);
            });
        }
        entries.set(key, pending);
        if (entries.size > limit) entries.delete(entries.keys().next().value);
        return pending;
    };
}

async function fetchJson(path) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
        const response = await fetch(`./search/${path}.json?v=${version}`, {signal: controller.signal});
        if (!response.ok) throw new Error(`Search HTTP ${response.status}`);
        return await response.json();
    } finally {
        clearTimeout(timer);
    }
}

const loadShard = cachedLoader(128, async number => {
    const [revision, postings] = await fetchJson(number);
    if (revision !== version) throw new Error("Index version mismatch");
    return postings;
});
const loadDetails = cachedLoader(50, url => fetchJson("docs/" + url.slice(2, -5)));

// Match search_index.shard_for(). Hash collisions only share a file, never matches.
function shardFor(gram) {
    const [first, second] = Array.from(gram);
    const hash = Math.imul(first.codePointAt(0), 0x9e3779b1) ^
        Math.imul(second?.codePointAt(0) || 0, 0x85ebca77);
    return hash >>> (32 - Number(shardBits));
}

async function positions(gram) {
    const shard = await loadShard(shardFor(gram));
    let total = 0;
    return (shard[gram] || []).map(gap => total += gap);
}

// Cover the term with pairs, overlapping the final pair for odd lengths.
function fragments(term) {
    const chars = Array.from(term);
    if (chars.length === 1) return [{gram: term, offset: 0}];
    const pairs = [];
    for (let i = 0; i < chars.length; i += 2) {
        const offset = Math.min(i, chars.length - 2);
        pairs.push({gram: chars[offset] + chars[offset + 1], offset});
    }
    return pairs;
}

// The shortest posting list is a useful starting point. The other lists must
// contain the exact relative positions, not merely the same document IDs.
function matchingIds(parts) {
    if (Array.from(parts[0].gram).length === 1) {
        return new Set(parts[0].hits);
    }
    parts.sort((a, b) => a.hits.length - b.hits.length);
    const first = parts.shift();
    let starts = first.hits.map(position => position - first.offset);
    for (const {offset, hits} of parts) {
        if (!starts.length) break;
        let cursor = 0;
        starts = starts.filter(start => {
            while (cursor < hits.length && hits[cursor] < start + offset) cursor++;
            return hits[cursor] === start + offset;
        });
    }
    const docs = catalog();
    const matches = new Set();
    let id = 0;
    for (const start of starts) {
        while (id + 1 < docs.length && docs[id + 1].start <= start) id++;
        matches.add(id);
    }
    return matches;
}

function buildQuery(raw) {
    const lower = raw.toLowerCase();
    const phrases = [];
    const remaining = lower.replace(/"([^"]+)"/g, (_, phrase) => {
        phrases.push(phrase);
        return " ";
    });
    const tokens = remaining.split(/\s+/).filter(Boolean);
    const terms = [...new Set([...phrases, ...tokens])];
    return {lower, phrases, tokens, terms, highlights: terms.slice(0, 8)};
}

function scoreDoc(doc, query) {
    const title = doc.titleLower;
    let score = title.includes(query.lower) ? 100 : 0;
    for (const phrase of query.phrases) score += title.includes(phrase) ? 60 : 20;
    for (const token of query.tokens) score += title.includes(token) ? 20 : 4;
    return score;
}

async function findMatches(query, id) {
    const groups = query.terms.map(fragments).sort((a, b) => b.length - a.length);
    const postings = new Map();
    // A long pasted phrase may contain hundreds of pairs. Check both ends
    // first, and stop requesting shards as soon as no document can match.
    for (const group of groups) {
        if (group.length > 2) group.splice(1, 0, group.pop());
        for (const part of group) postings.set(part.gram, null);
    }
    const grams = Array.from(postings.keys());
    let ids;
    for (let i = 0; i < grams.length; i += batchSize) {
        await Promise.all(grams.slice(i, i + batchSize).map(async gram => {
            postings.set(gram, await positions(gram));
        }));
        if (id !== requestId) return [];
        const sets = [];
        for (const group of groups) {
            const parts = group.filter(part => postings.get(part.gram));
            if (!parts.length) continue;
            for (const part of parts) part.hits = postings.get(part.gram);
            const candidates = matchingIds(parts);
            if (!candidates.size) return [];
            sets.push(candidates);
        }
        sets.sort((a, b) => a.size - b.size);
        ids = [...sets[0]].filter(docId => sets.every(set => set.has(docId)));
        if (!ids.length) return [];

        // A long, specific query often narrows to one page immediately. Check
        // those few candidates against the same text needed for their snippets.
        if (ids.length <= pageSize && grams.length - i - batchSize >= 3) {
            const docs = catalog();
            const details = await Promise.all(ids.map(docId => loadDetails(docs[docId].url)));
            ids = ids.filter((docId, index) => {
                const {excerpt, content} = details[index];
                const text = [docs[docId].title, excerpt, content].join(" ").toLowerCase();
                return query.terms.every(term => text.includes(term));
            });
            break;
        }
    }
    const docs = catalog();
    const matches = ids.map(docId => {
        const doc = docs[docId];
        return {doc, score: scoreDoc(doc, query), query};
    });
    return matches.sort((a, b) => (b.score - a.score) || (b.doc.created - a.doc.created));
}

const escapeRegExp = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const escapeHtml = (value) =>
    value
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");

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
    const terms = query.terms;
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

function retryButton(action) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "search-more";
    button.textContent = "重试";
    button.addEventListener("click", action);
    return button;
}

async function renderDetails(li, doc, query) {
    const excerpt = li.querySelector(".search-result-excerpt");
    excerpt.textContent = "正在加载摘录…";
    try {
        const details = await loadDetails(doc.url);
        if (!li.isConnected) return;
        excerpt.innerHTML = highlightText(buildSnippet(details, query), query.highlights);
        if (details.image) {
            const thumb = document.createElement("div");
            thumb.className = "search-result-thumb";
            const image = new Image();
            image.alt = "";
            image.loading = "lazy";
            image.addEventListener("error", () => thumb.remove(), {once: true});
            image.src = details.image;
            thumb.append(image);
            li.prepend(thumb);
        }
    } catch {
        excerpt.replaceChildren("未能加载摘录。", retryButton(() => renderDetails(li, doc, query)));
    }
}

function renderBatch() {
    const batch = lastResults.slice(lastRendered, lastRendered + pageSize);
    for (const {doc, query} of batch) {
        const li = document.createElement("li");
        li.className = "search-result";
        li.innerHTML = `<div class="search-result-body">
            <p class="search-result-title"><a target="_blank" rel="noopener noreferrer">${highlightText(doc.title, query.highlights)}</a></p>
            <p class="search-result-excerpt"></p>
        </div>`;
        li.querySelector("a").href = doc.url;
        resultsEl.append(li);
        renderDetails(li, doc, query);
    }
    lastRendered += batch.length;
    moreButton.style.display = lastRendered < lastResults.length ? "inline-flex" : "none";
}

async function searchAndRender(term, id) {
    const query = buildQuery(term);
    metaEl.textContent = "正在搜索…";
    try {
        const matches = await findMatches(query, id);
        if (id !== requestId) return;
        if (matches.length === 0) {
            metaEl.textContent = `没有找到与“${term}”相关的结果`;
            return;
        }
        const limit = matches.length > maxResults ? `，显示前 ${maxResults} 个` : "";
        metaEl.textContent = `找到 ${matches.length} 个与“${term}”相关的结果${limit}`;
        lastResults = matches.slice(0, maxResults);
        renderBatch();
    } catch (error) {
        if (id !== requestId) return;
        if (error.message === "Index version mismatch") {
            metaEl.textContent = "搜索索引已更新，请刷新页面后重试。";
        } else {
            metaEl.replaceChildren("未能加载搜索数据，请检查网络。", retryButton(() => schedule(0)));
        }
    }
}

function schedule(delay) {
    const id = ++requestId;
    clearTimeout(debounce);
    lastResults = [];
    lastRendered = 0;
    resultsEl.replaceChildren();
    moreButton.style.display = "none";
    metaEl.textContent = "";
    const term = input.value.trim();
    if (term) debounce = setTimeout(() => searchAndRender(term, id), delay);
}

input.addEventListener("compositionstart", () => {
    clearTimeout(debounce);
    requestId++;
});
input.addEventListener("input", event => {
    if (!event.isComposing) schedule(120);
});
input.addEventListener("compositionend", () => schedule(120));
input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.isComposing) schedule(0);
});
moreButton.addEventListener("click", renderBatch);
