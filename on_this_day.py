from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from theme import THEME_HEAD_SNIPPET, THEME_SWITCHER_HTML, write_theme_assets

BASE_URL = "https://l-m-sherlock.github.io/ZhiHuArchive"
CN_TZ = timezone(timedelta(hours=8))


def _format_updated_date(
    created_dt: datetime, updated_ts: int | float | None
) -> str:
    if not updated_ts:
        return ""
    updated_dt = datetime.fromtimestamp(updated_ts, CN_TZ)
    if updated_dt.date() == created_dt.date():
        return ""
    return updated_dt.strftime("%Y-%m-%d")


def build_on_this_day_data(
    articles: list[dict[str, Any]],
    answers: list[dict[str, Any]],
    censorship_data: dict[str, Any],
    restorations_data: dict[str, Any],
    locked_questions: set[str],
) -> dict[str, Any]:
    """Group articles and answers by MM-DD in UTC+08:00 for On This Day."""
    days: dict[str, list[dict[str, Any]]] = defaultdict(list)
    total_count = 0

    for article in articles:
        created_ts = article.get("created")
        if not created_ts:
            continue
        created_dt = datetime.fromtimestamp(created_ts, CN_TZ)
        day_key = created_dt.strftime("%m-%d")
        file_stem = str(article["file_stem"])
        article_path = f"/p/{file_stem}"
        is_censored = bool(censorship_data.get(article_path, False))
        restoration = restorations_data.get(article_path)
        column_title = ((article.get("column") or {}).get("title") or "").strip()
        author_name = ((article.get("author") or {}).get("name") or "").strip()

        item: dict[str, Any] = {
            "type": "article",
            "id": file_stem,
            "url": f"./{file_stem}.html",
            "zhihu_url": f"https://zhuanlan.zhihu.com/p/{file_stem}",
            "title": article.get("title") or "Untitled",
            "author": author_name,
            "year": created_dt.year,
            "time": created_dt.strftime("%H:%M"),
            "created": int(created_ts),
            "voteup_count": article.get("voteup_count", 0),
            "favorite_count": article.get("favorite_count"),
        }
        if column_title:
            item["column"] = column_title
        updated_date = _format_updated_date(created_dt, article.get("updated"))
        if updated_date:
            item["updated_date"] = updated_date
        if is_censored:
            item["censored"] = True
        if restoration and restoration.get("label"):
            item["restored_label"] = restoration["label"]

        days[day_key].append(item)
        total_count += 1

    for answer in answers:
        created_ts = answer.get("created_time")
        if not created_ts:
            continue
        created_dt = datetime.fromtimestamp(created_ts, CN_TZ)
        day_key = created_dt.strftime("%m-%d")
        file_stem = str(answer["file_stem"])
        question = answer.get("question") or {}
        question_id = str(question.get("id") or "")
        question_title = question.get("title") or "Untitled"
        zhihu_url = (
            f"https://www.zhihu.com/question/{question_id}/answer/{file_stem}"
            if question_id
            else f"https://www.zhihu.com/answer/{file_stem}"
        )
        answer_path = f"/answer/{file_stem}"
        is_locked = bool(question_id) and question_id in locked_questions
        is_censored = bool(censorship_data.get(answer_path, False))
        restoration = restorations_data.get(answer_path)
        author_name = ((answer.get("author") or {}).get("name") or "").strip()

        item = {
            "type": "answer",
            "id": file_stem,
            "url": f"./{file_stem}.html",
            "zhihu_url": zhihu_url,
            "title": question_title,
            "author": author_name,
            "year": created_dt.year,
            "time": created_dt.strftime("%H:%M"),
            "created": int(created_ts),
            "voteup_count": answer.get("voteup_count", 0),
            "favorite_count": answer.get("favorite_count"),
        }
        updated_date = _format_updated_date(created_dt, answer.get("updated_time"))
        if updated_date:
            item["updated_date"] = updated_date
        if is_locked:
            item["locked"] = True
        if is_censored:
            item["censored"] = True
        if restoration and restoration.get("label"):
            item["restored_label"] = restoration["label"]

        days[day_key].append(item)
        total_count += 1

    sorted_days: dict[str, list[dict[str, Any]]] = {}
    for day_key in sorted(days.keys()):
        items = days[day_key]
        items.sort(key=lambda x: (-x["year"], -x["created"], x["id"]))
        sorted_days[day_key] = items

    return {
        "timezone": "+08:00",
        "total_count": total_count,
        "days": sorted_days,
    }


def render_on_this_day_html(base_url: str = BASE_URL) -> str:
    """Render the standalone On This Day HTML page."""
    page_url = f"{base_url.rstrip('/')}/on-this-day.html"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>历史上的今天 | Thoughts Memo 和 Jarrett Ye 的知乎备份</title>
    <meta property="og:type" content="website">
    <meta property="og:title" content="历史上的今天 | Thoughts Memo 和 Jarrett Ye 的知乎备份">
    <meta property="og:site_name" content="ZhiHu Archive for Thoughts Memo and Jarrett Ye">
    <meta property="og:url" content="{page_url}">
    <meta name="description" property="og:description" content="查看 Thoughts Memo 和 Jarrett Ye 在历年今天发布的知乎文章和回答">
    <meta property="twitter:card" content="summary">
    <meta name="twitter:title" content="历史上的今天 | Thoughts Memo 和 Jarrett Ye 的知乎备份">
    <meta name="twitter:description" content="查看 Thoughts Memo 和 Jarrett Ye 在历年今天发布的知乎文章和回答">
    <style>
        :root {{
            color-scheme: light;
            --text: #1f2937;
            --muted: #6b7280;
            --subtle: #9ca3af;
            --line: #e5e7eb;
            --soft: #f8fafc;
            --surface: #ffffff;
            --accent: #2563eb;
            --accent-strong: #1d4ed8;
        }}
        body {{
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            color: var(--text);
            line-height: 1.6;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
        }}
        a {{
            color: var(--accent);
            text-decoration: none;
            border-bottom: 1px solid rgba(37, 99, 235, 0.3);
            border-radius: 4px;
            padding: 0 0.1em;
            transition: color 0.2s ease, border-color 0.2s ease, background-color 0.2s ease;
        }}
        a:hover,
        a:focus-visible {{
            color: var(--accent-strong);
            border-bottom-color: rgba(29, 78, 216, 0.6);
            background-color: rgba(37, 99, 235, 0.08);
        }}
        a:focus-visible {{
            outline: none;
            box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.25);
        }}
        .top-nav {{
            margin-bottom: 12px;
            font-size: 0.95em;
        }}
        h1 {{
            margin: 0 0 6px;
            font-size: 1.8em;
            line-height: 1.3;
        }}
        .subtitle {{
            margin: 0 0 20px;
            color: var(--muted);
            font-size: 0.95em;
        }}
        .controls-card {{
            background: var(--soft);
            border: 1px solid var(--line);
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 18px;
        }}
        .control-row {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 8px;
        }}
        .control-row + .control-row {{
            margin-top: 12px;
            padding-top: 12px;
            border-top: 1px solid var(--line);
        }}
        .control-label {{
            font-size: 0.88em;
            color: var(--muted);
            margin-right: 2px;
        }}
        .date-select,
        .sort-select {{
            padding: 6px 10px;
            border: 1px solid #d1d5db;
            border-radius: 8px;
            background: var(--surface);
            color: var(--text);
            font-size: 0.92em;
            cursor: pointer;
        }}
        .btn {{
            padding: 6px 12px;
            border: 1px solid #d1d5db;
            border-radius: 8px;
            background: var(--surface);
            color: var(--text);
            font-size: 0.9em;
            cursor: pointer;
            transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
        }}
        .btn:hover {{
            border-color: #93c5fd;
            background: #eff6ff;
            color: var(--accent-strong);
        }}
        .btn-primary {{
            border-color: var(--accent);
            background: var(--accent);
            color: #ffffff;
        }}
        .btn-primary:hover {{
            border-color: var(--accent-strong);
            background: var(--accent-strong);
            color: #ffffff;
        }}
        .pill-group {{
            display: inline-flex;
            flex-wrap: wrap;
            gap: 6px;
        }}
        .pill {{
            padding: 4px 10px;
            border: 1px solid #d1d5db;
            border-radius: 999px;
            background: var(--surface);
            color: #374151;
            font-size: 0.86em;
            cursor: pointer;
            transition: all 0.15s ease;
        }}
        .pill:hover {{
            border-color: #93c5fd;
            color: var(--accent-strong);
        }}
        .pill.active {{
            border-color: var(--accent);
            background: var(--accent);
            color: #ffffff;
        }}
        .spacer {{
            flex: 1 1 auto;
        }}
        .summary-bar {{
            margin: 0 0 18px;
            font-size: 0.96em;
            color: #374151;
        }}
        .summary-bar strong {{
            color: var(--text);
        }}
        .year-group {{
            margin-bottom: 24px;
        }}
        .year-heading {{
            margin: 0 0 10px;
            padding-bottom: 6px;
            border-bottom: 1px solid var(--line);
            font-size: 1.2em;
            display: flex;
            align-items: baseline;
            gap: 8px;
        }}
        .year-count {{
            font-size: 0.78em;
            font-weight: normal;
            color: var(--muted);
        }}
        .item-list {{
            list-style: none;
            padding: 0;
            margin: 0;
        }}
        .item-card {{
            padding: 10px 0;
            border-bottom: 1px solid #f3f4f6;
        }}
        .item-card:last-child {{
            border-bottom: none;
        }}
        .item-title-row {{
            display: flex;
            align-items: baseline;
            gap: 8px;
            margin-bottom: 4px;
        }}
        .badge {{
            display: inline-block;
            flex-shrink: 0;
            padding: 1px 7px;
            border-radius: 999px;
            font-size: 0.78em;
            font-weight: 500;
            line-height: 1.5;
            white-space: nowrap;
        }}
        .badge-article {{
            background: #eff6ff;
            color: #1d4ed8;
            border: 1px solid #bfdbfe;
        }}
        .badge-answer {{
            background: #f0fdf4;
            color: #15803d;
            border: 1px solid #bbf7d0;
        }}
        .item-title {{
            font-size: 1.02em;
            font-weight: 500;
            min-width: 0;
            overflow-wrap: anywhere;
        }}
        .item-meta {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px 10px;
            font-size: 0.86em;
            color: var(--muted);
        }}
        .item-meta .sep {{
            color: #d1d5db;
        }}
        .zhihu-link {{
            font-size: 0.92em;
            color: var(--muted);
            border-bottom-color: rgba(107, 114, 128, 0.35);
        }}
        .locked {{
            background-color: #dbeafe;
            border-bottom-color: rgba(37, 99, 235, 0.45);
            color: #1e3a5f;
        }}
        .censored {{
            background-color: #fef08a;
            border-bottom-color: rgba(202, 138, 4, 0.6);
            color: #1f2937;
        }}
        .restored {{
            background-color: #fed7aa;
            border-bottom-color: rgba(234, 88, 12, 0.65);
            color: #7c2d12;
        }}
        .state-box {{
            padding: 28px 18px;
            text-align: center;
            color: var(--muted);
            border: 1px dashed #d1d5db;
            border-radius: 12px;
            background: var(--soft);
        }}
        .state-box code {{
            background: #e5e7eb;
            color: var(--text);
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 0.9em;
        }}
        .footer-note {{
            margin-top: 28px;
            padding-top: 12px;
            border-top: 1px solid var(--line);
            font-size: 0.85em;
            color: var(--muted);
        }}
    </style>
    {THEME_HEAD_SNIPPET}
</head>
<body data-pagefind-ignore="all">
    <nav class="top-nav top-bar">
        <a href="./index.html">&larr; 返回首页目录</a>
        {THEME_SWITCHER_HTML}
    </nav>

    <h1>历史上的今天</h1>
    <p class="subtitle">Thoughts Memo 和 Jarrett Ye 在历年这一天发布的知乎文章与回答（按北京时间创建时间归类）。</p>

    <section class="controls-card" aria-label="日期与筛选控件">
        <div class="control-row">
            <span class="control-label">日期</span>
            <select id="month-select" class="date-select" aria-label="选择月份"></select>
            <select id="day-select" class="date-select" aria-label="选择日期"></select>
            <button id="prev-day-btn" class="btn" type="button">前一天</button>
            <button id="next-day-btn" class="btn" type="button">后一天</button>
            <button id="today-btn" class="btn btn-primary" type="button">回到今天</button>
            <button id="random-day-btn" class="btn" type="button">随机一天</button>
        </div>
        <div class="control-row">
            <span class="control-label">类型</span>
            <div id="type-filters" class="pill-group" role="group" aria-label="类型筛选">
                <button class="pill active" type="button" data-type="all">全部</button>
                <button class="pill" type="button" data-type="article">文章</button>
                <button class="pill" type="button" data-type="answer">回答</button>
            </div>
            <span class="control-label">账号</span>
            <div id="author-filters" class="pill-group" role="group" aria-label="账号筛选">
                <button class="pill active" type="button" data-author="all">全部账号</button>
                <button class="pill" type="button" data-author="Thoughts Memo">Thoughts Memo</button>
                <button class="pill" type="button" data-author="Jarrett Ye">Jarrett Ye</button>
            </div>
            <span class="spacer"></span>
            <select id="sort-select" class="sort-select" aria-label="排序方式">
                <option value="year-desc">按年份从新到旧</option>
                <option value="year-asc">按年份从旧到新</option>
                <option value="favorite-desc">按收藏量从高到低</option>
            </select>
        </div>
    </section>

    <div id="summary-bar" class="summary-bar"></div>
    <main id="content-root">
        <div class="state-box">正在加载历史上的今天数据...</div>
    </main>

    <footer class="footer-note">
        状态高亮说明：<span class="censored">黄色 (censored)</span> 表示被屏蔽内容，<span class="restored">橙色 (edited)</span> 表示曾被删改并已恢复删节内容，<span class="locked">蓝色 (locked)</span> 表示原问题暂不支持新增或更新回答。
    </footer>

    <script type="module">
        const DAYS_IN_MONTH = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
        const ALL_DAYS = [];
        for (let m = 1; m <= 12; m += 1) {{
            for (let d = 1; d <= DAYS_IN_MONTH[m - 1]; d += 1) {{
                ALL_DAYS.push(`${{String(m).padStart(2, "0")}}-${{String(d).padStart(2, "0")}}`);
            }}
        }}
        const VALID_DAY_SET = new Set(ALL_DAYS);

        const monthSelect = document.getElementById("month-select");
        const daySelect = document.getElementById("day-select");
        const prevBtn = document.getElementById("prev-day-btn");
        const nextBtn = document.getElementById("next-day-btn");
        const todayBtn = document.getElementById("today-btn");
        const randomBtn = document.getElementById("random-day-btn");
        const typeFiltersEl = document.getElementById("type-filters");
        const authorFiltersEl = document.getElementById("author-filters");
        const sortSelect = document.getElementById("sort-select");
        const summaryBar = document.getElementById("summary-bar");
        const contentRoot = document.getElementById("content-root");

        const getBasePath = () => {{
            const url = new URL(window.location.href);
            let basePath = url.pathname;
            if (!basePath.endsWith("/")) {{
                basePath = basePath.substring(0, basePath.lastIndexOf("/") + 1);
            }}
            return basePath;
        }};

        const getTodayKey = () => {{
            const now = new Date();
            const m = String(now.getMonth() + 1).padStart(2, "0");
            const d = String(now.getDate()).padStart(2, "0");
            return `${{m}}-${{d}}`;
        }};

        const parseDayParam = () => {{
            const params = new URLSearchParams(window.location.search);
            const raw = (params.get("date") || "").trim();
            if (VALID_DAY_SET.has(raw)) {{
                return raw;
            }}
            const match = raw.match(/^(\\d{{1,2}})-(\\d{{1,2}})$/);
            if (match) {{
                const normalized = `${{match[1].padStart(2, "0")}}-${{match[2].padStart(2, "0")}}`;
                if (VALID_DAY_SET.has(normalized)) {{
                    return normalized;
                }}
            }}
            return null;
        }};

        const formatDayLabel = (dayKey) => {{
            const [m, d] = dayKey.split("-").map((v) => parseInt(v, 10));
            return `${{m}} 月 ${{d}} 日`;
        }};

        const favoriteLabel = (count) =>
            count === null || count === undefined ? "收藏数未知" : `${{count}} 收藏`;

        const state = {{
            data: null,
            dayKey: parseDayParam() || getTodayKey(),
            typeFilter: "all",
            authorFilter: "all",
            sortBy: "year-desc",
        }};

        const populateMonthOptions = () => {{
            monthSelect.innerHTML = "";
            for (let m = 1; m <= 12; m += 1) {{
                const opt = document.createElement("option");
                opt.value = String(m).padStart(2, "0");
                opt.textContent = `${{m}} 月`;
                monthSelect.appendChild(opt);
            }}
        }};

        const populateDayOptions = (monthStr, selectedDayStr) => {{
            const monthIdx = parseInt(monthStr, 10) - 1;
            const maxDay = DAYS_IN_MONTH[monthIdx] || 31;
            daySelect.innerHTML = "";
            for (let d = 1; d <= maxDay; d += 1) {{
                const val = String(d).padStart(2, "0");
                const opt = document.createElement("option");
                opt.value = val;
                opt.textContent = `${{d}} 日`;
                daySelect.appendChild(opt);
            }}
            const clamped = Math.min(parseInt(selectedDayStr, 10) || 1, maxDay);
            daySelect.value = String(clamped).padStart(2, "0");
        }};

        const syncControlsFromDayKey = () => {{
            const [m, d] = state.dayKey.split("-");
            monthSelect.value = m;
            populateDayOptions(m, d);
        }};

        const syncUrl = () => {{
            const url = new URL(window.location.href);
            if (state.dayKey === getTodayKey()) {{
                url.searchParams.delete("date");
            }} else {{
                url.searchParams.set("date", state.dayKey);
            }}
            window.history.replaceState(null, "", url.toString());
        }};

        const shiftDay = (delta) => {{
            const idx = ALL_DAYS.indexOf(state.dayKey);
            if (idx === -1) return;
            const nextIdx = (idx + delta + ALL_DAYS.length) % ALL_DAYS.length;
            setDay(ALL_DAYS[nextIdx]);
        }};

        const setDay = (dayKey) => {{
            if (!VALID_DAY_SET.has(dayKey)) return;
            state.dayKey = dayKey;
            syncControlsFromDayKey();
            syncUrl();
            render();
        }};

        const buildItemElement = (item, showFullDate) => {{
            const li = document.createElement("li");
            li.className = "item-card";

            const titleRow = document.createElement("div");
            titleRow.className = "item-title-row";

            const badge = document.createElement("span");
            badge.className = `badge ${{item.type === "article" ? "badge-article" : "badge-answer"}}`;
            badge.textContent = item.type === "article" ? "文章" : "回答";
            titleRow.appendChild(badge);

            const link = document.createElement("a");
            link.href = item.url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            const classes = ["item-title"];
            if (item.locked) classes.push("locked");
            if (item.censored) classes.push("censored");
            if (item.restored_label) classes.push("restored");
            link.className = classes.join(" ");

            let titleText = item.title || "Untitled";
            if (item.censored) titleText += " (censored)";
            if (item.restored_label) titleText += ` (${{item.restored_label}})`;
            link.textContent = titleText;
            if (item.locked) {{
                const lockedSpan = document.createElement("span");
                lockedSpan.title = "知乎暂不支持新增和更新回答";
                lockedSpan.textContent = " (locked)";
                link.appendChild(lockedSpan);
            }}
            titleRow.appendChild(link);
            li.appendChild(titleRow);

            const metaRow = document.createElement("div");
            metaRow.className = "item-meta";

            const metaParts = [];
            if (item.author) metaParts.push(item.author);
            if (item.column) metaParts.push(`专栏：${{item.column}}`);
            metaParts.push(showFullDate ? `${{item.year}}-${{state.dayKey}} ${{item.time}}` : item.time);
            if (item.updated_date) metaParts.push(`更新于 ${{item.updated_date}}`);
            metaParts.push(`${{favoriteLabel(item.favorite_count)}} · ${{item.voteup_count}} 赞同`);

            metaParts.forEach((part, index) => {{
                if (index > 0) {{
                    const sep = document.createElement("span");
                    sep.className = "sep";
                    sep.textContent = "·";
                    metaRow.appendChild(sep);
                }}
                const span = document.createElement("span");
                span.textContent = part;
                metaRow.appendChild(span);
            }});

            if (item.zhihu_url) {{
                const sep = document.createElement("span");
                sep.className = "sep";
                sep.textContent = "·";
                metaRow.appendChild(sep);

                const ext = document.createElement("a");
                ext.className = "zhihu-link";
                ext.href = item.zhihu_url;
                ext.target = "_blank";
                ext.rel = "noopener noreferrer";
                ext.textContent = "知乎原文 ↗";
                metaRow.appendChild(ext);
            }}

            li.appendChild(metaRow);
            return li;
        }};

        const render = () => {{
            if (!state.data) return;

            const allItems = (state.data.days && state.data.days[state.dayKey]) || [];
            const filtered = allItems.filter((item) => {{
                if (state.typeFilter !== "all" && item.type !== state.typeFilter) return false;
                if (state.authorFilter !== "all" && item.author !== state.authorFilter) return false;
                return true;
            }});

            const articleCount = filtered.filter((i) => i.type === "article").length;
            const answerCount = filtered.filter((i) => i.type === "answer").length;
            const dayLabel = formatDayLabel(state.dayKey);
            const isToday = state.dayKey === getTodayKey();

            summaryBar.innerHTML = "";
            const strongDate = document.createElement("strong");
            strongDate.textContent = isToday ? `${{dayLabel}}（今天）` : dayLabel;
            summaryBar.appendChild(strongDate);

            if (filtered.length > 0) {{
                const years = filtered.map((i) => i.year);
                const minY = Math.min(...years);
                const maxY = Math.max(...years);
                const spanText = minY === maxY ? `${{minY}} 年` : `${{minY}}–${{maxY}} 年`;
                const text = document.createTextNode(
                    ` 共有 ${{filtered.length}} 篇创作（${{articleCount}} 篇文章 · ${{answerCount}} 篇回答），横跨 ${{spanText}}。`
                );
                summaryBar.appendChild(text);
            }} else {{
                const text = document.createTextNode(" 在当前筛选条件下没有匹配的创作记录。");
                summaryBar.appendChild(text);
            }}

            contentRoot.innerHTML = "";
            if (filtered.length === 0) {{
                const empty = document.createElement("div");
                empty.className = "state-box";
                const msg = document.createElement("p");
                msg.textContent = allItems.length === 0
                    ? `${{dayLabel}} 暂无已归档的创作记录。`
                    : `${{dayLabel}} 共有 ${{allItems.length}} 篇创作，但当前筛选条件下无匹配项。`;
                empty.appendChild(msg);
                if (allItems.length > 0) {{
                    const resetBtn = document.createElement("button");
                    resetBtn.className = "btn";
                    resetBtn.type = "button";
                    resetBtn.textContent = "重置筛选条件";
                    resetBtn.addEventListener("click", () => {{
                        state.typeFilter = "all";
                        state.authorFilter = "all";
                        updatePillStates();
                        render();
                    }});
                    empty.appendChild(resetBtn);
                }}
                contentRoot.appendChild(empty);
                return;
            }}

            if (state.sortBy === "favorite-desc") {{
                const sorted = [...filtered].sort((a, b) => {{
                    const fa = a.favorite_count ?? -1;
                    const fb = b.favorite_count ?? -1;
                    if (fb !== fa) return fb - fa;
                    if (b.voteup_count !== a.voteup_count) return b.voteup_count - a.voteup_count;
                    return b.created - a.created;
                }});
                const ul = document.createElement("ul");
                ul.className = "item-list";
                sorted.forEach((item) => ul.appendChild(buildItemElement(item, true)));
                contentRoot.appendChild(ul);
                return;
            }}

            const yearOrder = state.sortBy === "year-asc" ? 1 : -1;
            const grouped = new Map();
            const sorted = [...filtered].sort((a, b) => {{
                if (a.year !== b.year) return (a.year - b.year) * yearOrder;
                return (a.created - b.created) * yearOrder;
            }});
            sorted.forEach((item) => {{
                if (!grouped.has(item.year)) grouped.set(item.year, []);
                grouped.get(item.year).push(item);
            }});

            grouped.forEach((items, year) => {{
                const section = document.createElement("section");
                section.className = "year-group";

                const heading = document.createElement("h2");
                heading.className = "year-heading";
                heading.textContent = `${{year}} 年`;
                const countSpan = document.createElement("span");
                countSpan.className = "year-count";
                countSpan.textContent = `${{items.length}} 篇`;
                heading.appendChild(countSpan);
                section.appendChild(heading);

                const ul = document.createElement("ul");
                ul.className = "item-list";
                items.forEach((item) => ul.appendChild(buildItemElement(item, false)));
                section.appendChild(ul);

                contentRoot.appendChild(section);
            }});
        }};

        const updatePillStates = () => {{
            typeFiltersEl.querySelectorAll(".pill").forEach((btn) => {{
                btn.classList.toggle("active", btn.dataset.type === state.typeFilter);
            }});
            authorFiltersEl.querySelectorAll(".pill").forEach((btn) => {{
                btn.classList.toggle("active", btn.dataset.author === state.authorFilter);
            }});
        }};

        const bindEvents = () => {{
            monthSelect.addEventListener("change", () => {{
                populateDayOptions(monthSelect.value, daySelect.value);
                setDay(`${{monthSelect.value}}-${{daySelect.value}}`);
            }});
            daySelect.addEventListener("change", () => {{
                setDay(`${{monthSelect.value}}-${{daySelect.value}}`);
            }});
            prevBtn.addEventListener("click", () => shiftDay(-1));
            nextBtn.addEventListener("click", () => shiftDay(1));
            todayBtn.addEventListener("click", () => setDay(getTodayKey()));
            randomBtn.addEventListener("click", () => {{
                const pool = state.data && state.data.days ? Object.keys(state.data.days) : ALL_DAYS;
                if (pool.length === 0) return;
                let pick = pool[Math.floor(Math.random() * pool.length)];
                if (pool.length > 1 && pick === state.dayKey) {{
                    pick = pool[(pool.indexOf(pick) + 1) % pool.length];
                }}
                setDay(pick);
            }});
            typeFiltersEl.addEventListener("click", (event) => {{
                const btn = event.target.closest(".pill");
                if (!btn) return;
                state.typeFilter = btn.dataset.type;
                updatePillStates();
                render();
            }});
            authorFiltersEl.addEventListener("click", (event) => {{
                const btn = event.target.closest(".pill");
                if (!btn) return;
                state.authorFilter = btn.dataset.author;
                updatePillStates();
                render();
            }});
            sortSelect.addEventListener("change", () => {{
                state.sortBy = sortSelect.value;
                render();
            }});
        }};

        const init = async () => {{
            populateMonthOptions();
            syncControlsFromDayKey();
            bindEvents();

            const dataUrl = getBasePath() + "on-this-day-data.json";
            try {{
                const response = await fetch(dataUrl);
                if (!response.ok) {{
                    throw new Error(`HTTP ${{response.status}}`);
                }}
                state.data = await response.json();
                render();
            }} catch (error) {{
                contentRoot.innerHTML = "";
                const box = document.createElement("div");
                box.className = "state-box";
                const p1 = document.createElement("p");
                p1.textContent = "加载 on-this-day-data.json 失败。";
                const p2 = document.createElement("p");
                p2.innerHTML = "如果是在本地直接通过 <code>file://</code> 打开，请改用本地静态服务预览：<code>python3 -m http.server 8000 -d html</code>";
                box.appendChild(p1);
                box.appendChild(p2);
                contentRoot.appendChild(box);
            }}
        }};

        init();
    </script>
</body>
</html>
"""


def generate_on_this_day(
    articles: list[dict[str, Any]],
    answers: list[dict[str, Any]],
    censorship_data: dict[str, Any],
    restorations_data: dict[str, Any],
    locked_questions: set[str],
    output_dir: Path | str = Path("html"),
    base_url: str = BASE_URL,
) -> dict[str, Any]:
    """Write on-this-day-data.json and on-this-day.html into output_dir."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    data = build_on_this_day_data(
        articles=articles,
        answers=answers,
        censorship_data=censorship_data,
        restorations_data=restorations_data,
        locked_questions=locked_questions,
    )
    with open(out_path / "on-this-day-data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    html_content = render_on_this_day_html(base_url=base_url)
    with open(out_path / "on-this-day.html", "w", encoding="utf-8") as f:
        f.write(html_content)

    write_theme_assets(out_path)

    return data


def _load_archive_inputs(root: Path = Path(".")) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
    dict[str, Any],
    set[str],
]:
    with open(root / "censorship.json", "r", encoding="utf-8") as f:
        censorship_data = json.load(f)
    with open(root / "restorations.json", "r", encoding="utf-8") as f:
        restorations_data = json.load(f)
    with open(root / "question_locks.json", "r", encoding="utf-8") as f:
        locked_questions = set(json.load(f))
    with open(root / "favorite_counts.json", "r", encoding="utf-8") as f:
        favorite_counts = {
            path: count for path, (_, count) in json.load(f).items()
        }

    articles: list[dict[str, Any]] = []
    for file in (root / "article").glob("*.json"):
        with open(file, "r", encoding="utf-8") as f:
            data = json.load(f)
            data["file_stem"] = file.stem
            data["favorite_count"] = favorite_counts.get(
                f"/p/{file.stem}", data.get("favlists_count")
            )
            articles.append(data)

    answers: list[dict[str, Any]] = []
    for file in (root / "answer").glob("*.json"):
        with open(file, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                print(file.stem, "is not a valid json file")
                continue
            if "error" in data:
                print(data["error"], file.stem)
                continue
            data["file_stem"] = file.stem
            data["favorite_count"] = favorite_counts.get(f"/answer/{file.stem}")
            answers.append(data)

    return articles, answers, censorship_data, restorations_data, locked_questions


def main() -> None:
    articles, answers, censorship_data, restorations_data, locked_questions = (
        _load_archive_inputs()
    )
    data = generate_on_this_day(
        articles=articles,
        answers=answers,
        censorship_data=censorship_data,
        restorations_data=restorations_data,
        locked_questions=locked_questions,
    )
    print(
        f"Generated html/on-this-day.html and html/on-this-day-data.json "
        f"({data['total_count']} items across {len(data['days'])} days)"
    )


if __name__ == "__main__":
    main()
