(() => {
    const stack = [];
    const noteLinks = new WeakMap();
    const preview = document.createElement('aside');
    preview.className = 'ref-preview';
    preview.id = 'ref-preview';
    preview.setAttribute('aria-label', '注释预览');
    let active;
    let restoringFocus = false;
    let timer;

    function element(tag, className, text = '') {
        const node = document.createElement(tag);
        node.className = className;
        node.textContent = text;
        return node;
    }

    function closePreview() {
        clearTimeout(timer);
        active?.removeAttribute('aria-describedby');
        active = null;
        preview.remove();
    }

    function placePreview() {
        if (!active) return;
        const rect = active.getBoundingClientRect();
        const height = document.documentElement.clientHeight;
        const width = document.documentElement.clientWidth;
        if (rect.bottom < 0 || rect.top > height) return closePreview();
        const below = height - rect.bottom - 20;
        const above = rect.top - 20;
        const flip = below < 400 && above > below;
        preview.style.maxHeight = Math.min(400, flip ? above : below) + 'px';
        const top = flip ? rect.top - preview.offsetHeight - 8 : rect.bottom + 8;
        const left = Math.max(12, Math.min(rect.left - 24, width - preview.offsetWidth - 12));
        preview.style.top = top + 'px';
        preview.style.left = left + 'px';
        preview.style.setProperty('--tip', (rect.left + rect.width / 2 - left) + 'px');
        preview.classList.toggle('above', flip);
    }

    function leave() {
        clearTimeout(timer);
        timer = setTimeout(() => {
            if (!preview.matches(':hover, :focus-within') &&
                !active?.matches(':hover')) closePreview();
        }, 180);
    }

    // Only load generated pages alongside the current archive page.
    function local(link) {
        return link && /^\.\/\d+\.html$/.test(link.getAttribute('href'));
    }

    async function readArticle(link, container) {
        if (location.protocol === 'file:') return;
        try {
            const response = await fetch(link.href, {mode: 'same-origin'});
            if (!response.ok) throw new Error(response.status);
            // Parse inertly so headers, comment widgets and scripts never run.
            const html = await response.text();
            if (!container.isConnected) return;
            const template = document.createElement('template');
            template.innerHTML = html;
            const page = template.content;
            const article = page.querySelector('article[data-pagefind-body]');
            if (!article) throw new Error('Missing article');
            article.querySelectorAll('script, style, iframe, object, embed, .question-detail-box')
                .forEach(el => el.remove());
            article.querySelectorAll('img').forEach(img => img.loading = 'lazy');
            bindNotes(article);
            article.querySelectorAll('section[data-pagefind-ignore], .column, p[data-pagefind-ignore]')
                .forEach(el => el.remove());
            article.querySelectorAll('[id]').forEach(el => el.removeAttribute('id'));
            while (article.lastElementChild?.matches('hr')) article.lastElementChild.remove();
            const title = container.querySelector('.ref-title');
            title.textContent = page.querySelector('header h1')?.textContent || title.textContent;
            container.querySelector('.ref-excerpt').replaceWith(article);
            if (container.closest('.ref-pane')) markChain();
            placePreview();
        } catch {
            // The embedded excerpt remains readable when the full page is unavailable.
            const excerpt = container.querySelector('.ref-excerpt');
            if (!link.dataset.excerpt && excerpt) {
                excerpt.textContent = '暂时无法加载正文，请独立打开。';
                const title = container.querySelector('.ref-title');
                if (title.textContent === '加载中…') title.textContent = '未找到备份';
            }
        }
    }

    function metadata(info) {
        const meta = element('div', 'ref-meta');
        meta.append(element('span', '', info.author),
            element('span', '', `▲ ${info.votes} · ${info.minutes} 分钟`));
        return meta;
    }

    function content(link, note = '') {
        const box = element('div', 'ref-content');
        const info = link?.dataset;
        if (info?.author) {
            const meta = metadata(info);
            const read = element('a', 'ref-read', '站内阅读 ↗');
            read.href = link.getAttribute('href');
            meta.append(read);
            box.append(meta);
        }
        if (local(link)) {
            const title = element('a', 'ref-title', info.title || note || link.textContent);
            title.href = link.getAttribute('href');
            box.append(title);
            if (note && info.title && !info.title.includes(note)) {
                box.append(element('div', 'ref-note', note));
            }
            box.append(element('div', 'ref-excerpt', info.excerpt || '正在载入正文…'));
        } else {
            box.append(document.createTextNode(note || link.hostname));
            if (link) {
                const source = link.cloneNode(false);
                source.textContent = '查看来源 ↗';
                box.append(' ', source);
            }
        }
        return box;
    }

    function show(trigger, link, note) {
        clearTimeout(timer);
        if (active === trigger) return;
        closePreview();
        active = trigger;
        trigger.setAttribute('aria-describedby', preview.id);
        const box = content(link, note);
        preview.replaceChildren(box);
        preview.classList.toggle('rich', !!local(link));
        document.body.append(preview);
        placePreview();
        if (local(link)) readArticle(link, box);
    }

    const track = document.querySelector('.ref-track');
    const source = track.querySelector('.ref-source');
    const mobile = matchMedia('(max-width: 760px)');
    const spines = [];
    let pageWidth, spineWidth;

    // The columns scroll sideways together. Only their scrollable bodies move vertically.
    function updateSpines() {
        if (!stack.length || mobile.matches) return;
        const x = track.scrollLeft;
        const width = track.clientWidth;
        spines.forEach((button, index) => {
            const left = index * spineWidth;
            const right = width - (spines.length - index) * spineWidth;
            const next = (index + 1) * pageWidth - x;
            const foldedLeft = next <= left + spineWidth + 1;
            const foldedRight = index * pageWidth - x >= right - 1;
            button.hidden = !foldedLeft && !foldedRight;
            button.style.left = (foldedLeft ? left : right) + 'px';
            button.classList.toggle('right', foldedRight);
        });
    }

    function reveal(index) {
        closePreview();
        track.scrollTo({
            left: index * (pageWidth - spineWidth),
            behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
        });
    }

    function layout() {
        spines.splice(0).forEach(button => button.remove());
        document.documentElement.classList.toggle('reading-stack', !!stack.length);
        if (!stack.length) return;
        const panes = [source, ...stack.map(item => item.pane)];
        const width = track.clientWidth;
        const visible = mobile.matches ? 1 : Math.min(panes.length, Math.max(1, Math.floor(width / 550)));
        const folded = panes.length - visible;
        spineWidth = mobile.matches ? 0 : Math.min(40, width * 0.3 / Math.max(1, folded));
        pageWidth = mobile.matches ? width : Math.min(700, (width - spineWidth * folded) / visible);
        track.style.setProperty('--page-width', pageWidth + 'px');
        panes.forEach((pane, index) => {
            pane.style.setProperty('--inset', index * spineWidth + 'px');
            if (mobile.matches) return;
            const title = pane.querySelector('.ref-title, header h1').textContent.trim();
            const button = element('button', 'ref-spine', title);
            button.type = 'button';
            button.title = title;
            button.style.width = spineWidth + 'px';
            button.addEventListener('click', () => reveal(index));
            document.body.append(button);
            spines.push(button);
        });
        track.scrollLeft = track.scrollWidth;
        updateSpines();
    }

    function markChain() {
        stack.forEach((entry, i) => {
            const parent = i ? stack[i - 1].pane : source;
            const href = './' + entry.id + '.html';
            if (!entry.trigger) {
                entry.trigger = parent.querySelector(`.ref-trigger[href="${href}"]`) ||
                    parent.querySelector(`article a[href="${href}"]`);
                const info = noteLinks.get(entry.trigger)?.dataset;
                const box = entry.pane.querySelector('.ref-content');
                if (info?.author && !box.querySelector('.ref-meta')) box.prepend(metadata(info));
            }
            entry.trigger?.setAttribute('aria-current', 'true');
            const button = spines[i + 1];
            if (button) {
                button.textContent = entry.pane.querySelector('.ref-title').textContent;
                button.title = button.textContent;
            }
        });
    }

    function saveStack() {
        const url = new URL(location.href);
        url.searchParams.delete('stackedNotes');
        for (const {id} of stack) url.searchParams.append('stackedNotes', id);
        history.pushState(null, '', url);
    }

    function trimStack(count) {
        while (stack.length > count) {
            const {pane, trigger} = stack.pop();
            pane.remove();
            trigger?.removeAttribute('aria-current');
        }
    }

    // Preserve the citation's screen position as the original article changes width.
    function resizeSource(anchor) {
        const before = anchor.getBoundingClientRect().top;
        const oldScroll = source.scrollTop;
        layout();
        if (stack.length) {
            source.scrollTop += anchor.getBoundingClientRect().top - before;
        } else {
            window.scrollTo(0, anchor === root ? oldScroll : anchor.getBoundingClientRect().top + scrollY - before);
        }
    }

    function closePane(target = stack.at(-1).pane) {
        closePreview();
        const index = stack.findIndex(item => item.pane === target);
        const trigger = stack[index].trigger;
        trimStack(index);
        if (!index) resizeSource(trigger || root);
        else layout();
        saveStack();
        restoringFocus = true;
        trigger?.focus({preventScroll: true});
        restoringFocus = false;
    }

    function appendPane(id, link, trigger, note) {
        // Reuse a preview even if the request for its body is still in flight.
        const existing = preview.querySelector('.ref-title');
        const reuse = trigger && active === trigger &&
            existing?.getAttribute('href') === link.getAttribute('href');
        const box = reuse ? preview.firstElementChild : content(link, note);
        closePreview();
        const pane = element('aside', 'ref-pane');
        pane.setAttribute('aria-label', '站内阅读');
        const bar = element('div', 'ref-toolbar');
        const back = element('button', '', '← 返回');
        back.type = 'button';
        back.addEventListener('click', () => closePane(pane));
        const original = element('a', '', '独立打开 ↗');
        original.href = link.getAttribute('href');
        original.target = '_blank';
        original.rel = 'noopener noreferrer';
        bar.append(back, original);
        const title = box.querySelector('.ref-title');
        title.replaceWith(element('div', 'ref-title', title.textContent));
        box.querySelector('.ref-read')?.remove();
        pane.append(bar, box);
        stack.push({pane, trigger, id});
        track.append(pane);
        if (!reuse) readArticle(link, box);
    }

    function openPane(trigger, link, note) {
        const id = link.getAttribute('href').slice(2, -5);
        const parent = trigger.closest('.ref-pane');
        const index = stack.findIndex(item => item.pane === parent) + 1;
        if (stack[index]?.id === id) return reveal(index + 1);
        const first = !stack.length;
        trimStack(index);
        appendPane(id, link, trigger, note);
        if (first) resizeSource(trigger);
        else layout();
        markChain();
        saveStack();
        stack.at(-1).pane.querySelector('button').focus({preventScroll: true});
    }

    function restoreStack() {
        if (location.protocol === 'file:') return;
        closePreview();
        const ids = new URLSearchParams(location.search).getAll('stackedNotes')
            .filter(id => /^\d{1,20}$/.test(id));
        let keep = 0;
        while (keep < stack.length && stack[keep].id === ids[keep]) keep++;
        if (keep === ids.length && keep === stack.length) return;
        const anchor = stack[0]?.trigger || document.getElementById(location.hash.slice(1)) || root;
        const wasOpen = !!stack.length;
        trimStack(keep);
        for (const id of ids.slice(keep)) {
            const href = './' + id + '.html';
            const parent = stack.at(-1)?.pane || source;
            const link = parent.querySelector(`section a[href="${href}"]`) || element('a', '', '加载中…');
            link.href = href;
            appendPane(id, link);
        }
        if (wasOpen !== !!stack.length) resizeSource(anchor);
        else layout();
        markChain();
    }

    track.addEventListener('scroll', () => {
        closePreview();
        updateSpines();
    });
    window.addEventListener('resize', () => {
        if (stack.length) layout();
    });
    window.addEventListener('popstate', restoreStack);

    function bindPreview(trigger, link, text) {
        trigger.addEventListener('pointerenter', event => {
            if (event.pointerType === 'mouse' && !preview.contains(trigger)) {
                show(trigger, link, text);
            }
        });
        trigger.addEventListener('pointerleave', leave);
        trigger.addEventListener('focus', () => {
            if (!restoringFocus && trigger.matches(':focus-visible') && !preview.contains(trigger)) {
                show(trigger, link, text);
            }
        });
    }

    function bindNotes(article) {
        for (const link of article.querySelectorAll('a[href]')) {
            if (local(link)) bindPreview(link, link, '');
        }
        for (const note of article.querySelectorAll('sup[data-numero]')) {
            if (note.closest('.question-detail-body')) continue;
            const row = article.querySelector('#ref-' + CSS.escape(note.dataset.numero));
            if (!row) continue;
            const link = row.querySelector('a');
            const text = (note.dataset.text || '').trim();
            if (!link && !text) continue;
            const trigger = element(local(link) ? 'a' : 'button', 'ref-trigger',
                note.textContent || `[${note.dataset.numero}]`);
            if (local(link)) {
                trigger.href = link.getAttribute('href');
                noteLinks.set(trigger, link);
            } else trigger.type = 'button';
            trigger.setAttribute('aria-label', '注释 ' + note.dataset.numero);
            const id = 'note-' + note.dataset.numero;
            if (article === root && !document.getElementById(id)) trigger.id = id;
            note.replaceChildren(trigger);
            bindPreview(trigger, link, text);
            let touch = false;
            trigger.addEventListener('pointerdown', event => touch = event.pointerType === 'touch');
            trigger.addEventListener('click', event => {
                if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                if (local(link) && location.protocol === 'file:') return;
                event.preventDefault();
                event.stopPropagation();
                const inside = preview.contains(trigger);
                if (local(link) && (inside || !touch || event.detail === 0)) {
                    openPane(inside ? active : trigger, link, text);
                } else if (inside) {
                    const anchor = active;
                    closePreview();
                    show(anchor, link, text);
                } else {
                    show(trigger, link, text);
                }
            });
        }
    }

    const root = document.querySelector('article[data-pagefind-body]');
    if (!root) return;
    bindNotes(root);
    restoreStack();
    preview.addEventListener('pointerenter', () => clearTimeout(timer));
    preview.addEventListener('pointerleave', leave);
    document.addEventListener('click', event => {
        const link = event.target.closest('a');
        if (!local(link) || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey ||
            location.protocol === 'file:' || link.closest('.ref-toolbar')) return;
        if (!link.closest('.ref-content, article[data-pagefind-body]')) return;
        event.preventDefault();
        openPane(preview.contains(link) ? active : link, link);
    });
    function dismissOutside(event) {
        if (active && !active.contains(event.target) && !preview.contains(event.target)) closePreview();
    }
    document.addEventListener('pointerdown', dismissOutside);
    document.addEventListener('focusin', dismissOutside);
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            if (active) {
                if (preview.contains(document.activeElement)) active.focus();
                closePreview();
            } else if (stack.length) closePane();
        } else if (event.key === 'Tab' && active && event.target === active && !event.shiftKey) {
            const first = preview.querySelector('a');
            if (first) {
                event.preventDefault();
                first.focus({preventScroll: true});
            }
        }
    });
    window.addEventListener('resize', placePreview);
    document.addEventListener('scroll', event => {
        if (active && !preview.contains(event.target)) placePreview();
    }, true);
})();
