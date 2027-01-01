// Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
// SPDX-License-Identifier: MIT
//
// Outside-review collector (#178, #187, #179, #169, #190, #186). Run it in a browser tab that has the
// site's home page open (the built-in browser or Claude in Chrome), as one JavaScript call.
//
// It reads only what any visitor can: WordPress's public lists of published content and media, the
// site map when the lists are closed, the menus and sidebars on the home page and one page per
// top-level section, and a few live pages. It never signs in, never reads the users list or author
// names, and sends nothing anywhere: the result is saved as "<host> public-lists.json".
//
// It runs in the background, because a whole site takes longer than one call may wait. The call
// returns at once; read the progress with   JSON.stringify(window.__wpAudit.progress)   until
// "done" is true. The file downloads then. If the download doesn't arrive, window.__wpAudit.part(n)
// returns the file in 90,000-character parts, numbered from 0.
//
// Then:  python3 -I analyze_export.py "<host> public-lists.json" --out findings.json
(() => {
  const OPTIONS = {
    handChecks: true,       // axe-core and reflow at 320 px on the sampled pages (#179)
    samplePages: 3,         // the home page plus this many others for live checks
    sectionMenus: 6,        // inner pages whose menus and sidebars are read (#186)
    maxItemsPerType: 3000,
    maxLinkTests: 300,      // suspect internal links tested live (#187)
    axe: 'https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js',
    download: true,         // false: keep the file in window.__wpAudit only, to read with part(n)
  };
  if (window.__wpAudit && !window.__wpAudit.progress.done) return 'Already running: read window.__wpAudit.progress';
  const progress = {step: 'starting', done: false};
  const job = window.__wpAudit = {progress, json: '', part: n => job.json.slice(n * 90000, (n + 1) * 90000)};
  const host = location.hostname.replace(/^www\./, '');
  const api = location.origin + '/wp-json/wp/v2/';
  const notes = [];
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  let delay = 250;  // between requests; raised to the site's crawl delay if it asks for more
  const get = async (url, opts = {}) => {
    await sleep(delay);
    const r = await fetch(url, {credentials: 'omit', redirect: 'follow', ...opts});
    return r;
  };
  const getJSON = async url => {
    try {
      const r = await get(url);
      return {status: r.status, pages: Number(r.headers.get('X-WP-TotalPages') || 0),
              total: Number(r.headers.get('X-WP-Total') || 0), body: r.ok ? await r.json() : null};
    } catch (e) { return {status: 'blocked', body: null}; }
  };
  const norm = u => { try { const x = new URL(u, location.origin);
    return (x.hostname.replace(/^www\./, '') + x.pathname).replace(/\/+$/, '') + x.search; } catch (e) { return ''; } };
  const same = u => { try { return new URL(u, location.origin).hostname.replace(/^www\./, '') === host; } catch (e) { return false; } };
  const FILES = /\.(pdf|jpe?g|png|gif|webp|svg|docx?|xlsx?|pptx?|mp3|mp4|mov|zip|csv|txt)$/i;
  const clean = html => (html || '').replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<style[\s\S]*?<\/style>/gi, '')
                                  .replace(/\s(srcset|sizes|data-srcset)="[^"]*"/gi, '');

  async function run() {
    // 1. robots.txt: crawl delay and the site map's address.
    progress.step = 'robots.txt';
    let sitemapUrl = '';
    try {
      const t = await (await get(location.origin + '/robots.txt')).text();
      let all = false;
      for (const line of t.split(/\r?\n/)) {
        const [k, ...v] = line.split(':'); const key = k.trim().toLowerCase(), val = v.join(':').trim();
        if (key === 'user-agent') all = val === '*';
        if (key === 'crawl-delay' && all && Number(val) > 0) delay = Math.max(delay, Math.min(Number(val), 10) * 1000);
        if (key === 'sitemap' && !sitemapUrl) sitemapUrl = val;
      }
    } catch (e) { notes.push('robots.txt could not be read'); }

    // 2. Which public content types are listed, then count and read each (#169).
    progress.step = 'content types';
    const t = await getJSON(api + 'types');
    const skip = new Set(['attachment', 'wp_block', 'wp_template', 'wp_template_part', 'wp_navigation', 'wp_font_family',
                          'wp_font_face', 'wp_global_styles', 'nav_menu_item', 'product_variation', 'revision']);
    let bases = t.body ? Object.values(t.body).filter(x => x.rest_base && !skip.has(x.slug) &&
                  (!x.rest_namespace || x.rest_namespace === 'wp/v2') &&
                  !/popup|embed|template/i.test(x.slug)).map(x => [x.slug, x.rest_base]) : [];
    if (!bases.length) bases = [['page', 'pages'], ['post', 'posts']];
    const lists = {}, counts = {}, items = [];
    const fields = 'id,type,title,slug,link,status,content,date,modified,parent,featured_media';
    for (const [slug, base] of bases) {
      progress.step = 'reading ' + base;
      let n = 0, status = 200;
      for (let page = 1; n < OPTIONS.maxItemsPerType; page++) {
        const r = await getJSON(`${api}${base}?per_page=100&page=${page}&_fields=${fields}`);
        if (!r.body) { if (page === 1) status = r.status; break; }  // one past the end is a 400: stop there
        for (const it of r.body) { it.type = it.type || slug;
          if (it.content && it.content.rendered) it.content = {rendered: clean(it.content.rendered)};
          items.push(it); n++; }
        progress.items = items.length;
        if (r.body.length < 100 || (r.pages && page >= r.pages)) break;
      }
      lists[base] = {status, count: n};
      counts[slug] = n;
    }

    // 3. Media, with sizes where WordPress recorded them (#190).
    progress.step = 'reading media';
    const media = [];
    let mediaStatus = 200;
    for (let page = 1; page <= 100; page++) {
      const r = await getJSON(`${api}media?per_page=100&page=${page}&_fields=id,source_url,title,alt_text,date,post,mime_type,media_details`);
      if (!r.body) { if (page === 1) mediaStatus = r.status; break; }
      for (const m of r.body) media.push({id: m.id, url: m.source_url, title: m.title && m.title.rendered, alt: m.alt_text || '',
        date: m.date, parent: m.post || 0, mime: m.mime_type, bytes: (m.media_details && m.media_details.filesize) || null});
      progress.media = media.length;
      if (r.body.length < 100) break;
    }
    lists.media = {status: mediaStatus, count: media.length};
    const sized = media.filter(m => m.bytes);
    const storage = sized.length ? {
      bytes: sized.reduce((s, m) => s + m.bytes, 0), files_with_size: sized.length, files: media.length,
      by_type: sized.reduce((o, m) => { const k = (m.mime || 'other').split('/')[0]; o[k] = (o[k] || 0) + m.bytes; return o; }, {}),
      largest: [...sized].sort((a, b) => b.bytes - a.bytes).slice(0, 10).map(m => ({url: m.url, bytes: m.bytes})),
    } : null;

    // 4. Lists closed: the site map gives the addresses instead (never its users part).
    let sitemap = null;
    if (!items.length) {
      progress.step = 'reading the site map';
      const urls = [], seen = new Set();
      const read = async (u, depth) => {
        if (depth > 2 || seen.has(u) || urls.length >= 5000 || /user|author/i.test(u)) return;
        seen.add(u);
        let doc; try { doc = new DOMParser().parseFromString(await (await get(u)).text(), 'application/xml'); } catch (e) { return; }
        for (const s of doc.querySelectorAll('sitemap > loc')) await read(s.textContent.trim(), depth + 1);
        const kind = (u.match(/sitemap-(?:posts-)?([a-z_]+?)(?:-\d+)?\.xml/) || [])[1] || '';
        for (const e of doc.querySelectorAll('url')) { const loc = e.querySelector('loc'); if (!loc) continue;
          urls.push({loc: loc.textContent.trim(), lastmod: ((e.querySelector('lastmod') || {}).textContent || '').slice(0, 10), type: kind}); }
      };
      for (const u of [sitemapUrl, location.origin + '/wp-sitemap.xml', location.origin + '/sitemap_index.xml'].filter(Boolean)) {
        await read(u, 0); if (urls.length) { sitemap = {source: u, urls}; break; }
      }
      if (!sitemap) notes.push('no site map found');
    }

    // 5. Menus and sidebars: the home page, then one page per top-level section (#186).
    progress.step = 'reading menus';
    const AREAS = 'header, nav, footer, aside, [role=navigation], [role=complementary], .sidebar, .widget-area, .widget';
    const linksIn = doc => [...doc.querySelectorAll('a[href]')].map(a => { try { return new URL(a.getAttribute('href'), location.origin).href.split('#')[0]; } catch (e) { return ''; } })
                                .filter(h => h.startsWith('http'));
    const live = new Set(linksIn(document));
    const navLinks = [...document.querySelectorAll(AREAS)].flatMap(el => linksIn(el)).filter(u => same(u) && !FILES.test(u));
    const sections = [], firsts = new Set();
    for (const u of navLinks) { const seg = new URL(u).pathname.split('/').filter(Boolean)[0];
      if (seg && !firsts.has(seg) && !/^(wp-|feed|cart|checkout|my-account|login)/.test(seg)) { firsts.add(seg); sections.push(u); } }
    const menusReadOn = [location.origin + '/'];
    for (const u of sections.slice(0, OPTIONS.sectionMenus)) {
      try { const doc = new DOMParser().parseFromString(await (await get(u)).text(), 'text/html');
        for (const el of doc.querySelectorAll(AREAS)) for (const h of linksIn(el)) live.add(h);
        menusReadOn.push(u); } catch (e) { notes.push('menus not read on ' + u); }
    }

    // 6. Suspect internal links: in content, on this site, not a listed page or file. Tested live (#187).
    progress.step = 'testing links';
    const known = new Set([...items.map(i => norm(i.link)), ...media.map(m => norm(m.url)), norm(location.origin)]);
    const suspects = new Set();
    for (const it of items) for (const m of ((it.content && it.content.rendered) || '').matchAll(/href="([^"#]+)/g)) {
      const u = m[1].replace(/&amp;/g, '&').replace(/&#8221;|&#8243;|&quot;/g, '');
      if (!same(u) || FILES.test(new URL(u, location.origin).pathname) || known.has(norm(u))) continue;
      suspects.add(new URL(u, location.origin).href);
    }
    const tests = {};
    const list = [...suspects].slice(0, OPTIONS.maxLinkTests);
    for (let i = 0; i < list.length; i += 4) {
      await Promise.all(list.slice(i, i + 4).map(async u => {
        try {
          let r = await get(u, {method: 'HEAD'});
          if (r.status === 405 || r.status === 501) r = await get(u);
          tests[u] = {status: r.status, final: r.redirected ? r.url : ''};
        } catch (e) { tests[u] = {status: 'error', final: ''}; }
      }));
      progress.links_tested = Object.keys(tests).length;
    }
    if (suspects.size > list.length) notes.push(`${suspects.size - list.length} suspect links not tested (limit ${OPTIONS.maxLinkTests})`);

    // 7. Live checks on a few pages: axe-core at 1280 px, and page width at 320 px (#179).
    const inner = navLinks.filter(u => new URL(u).pathname.length > 1 && !new URL(u).search);
    const pick = [...new Set([...inner.filter(u => /contact|about|visit|event|hours|menu|shop|donate|join/i.test(u)), ...inner])];
    const pages = [];
    if (OPTIONS.handChecks) {
      const frame = (url, w) => new Promise(res => { const f = document.createElement('iframe');
        f.style.cssText = `position:absolute;left:-10000px;top:0;width:${w}px;height:900px;border:0`;
        let ok = false; f.onload = () => { ok = true; setTimeout(() => res(f), 1500); };
        setTimeout(() => ok || res(f), 20000); f.src = url; document.body.appendChild(f); });
      for (const url of [location.origin + '/', ...pick.slice(0, OPTIONS.samplePages)]) {
        progress.step = 'live checks: ' + url;
        const p = {url};
        try {
          const f = await frame(url, 1280), d = f.contentDocument, w = f.contentWindow;
          if (!d) throw new Error('page could not be opened in a frame');
          p.title = (d.title || '').split(/ [-|–] /)[0].slice(0, 80);
          p.lang = d.documentElement.lang || '';
          const vp = (d.querySelector('meta[name=viewport]') || {}).content || '';
          p.zoom_off = /user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0)?\b/i.test(vp);
          p.skip_link = [...d.links].some(a => /skip/i.test(a.textContent) && (a.getAttribute('href') || '').startsWith('#'));
          const ys = [...(d.body ? d.body.innerText : '').matchAll(/(?:©|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})/gi)].map(m => +m[1]);
          p.copyright = ys.length ? Math.max(...ys) : null;
          await new Promise((ok, bad) => { const s = d.createElement('script'); s.src = OPTIONS.axe; s.onload = ok;
            s.onerror = () => bad(new Error('axe-core could not load (the site may block outside scripts)')); d.head.appendChild(s); });
          const r = await w.axe.run(d, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']}});
          p.axe = r.violations.map(v => ({id: v.id, help: v.help, impact: v.impact, n: v.nodes.length,
            tags: v.tags.filter(x => /^wcag\d{3,4}$/.test(x)),
            sample: v.nodes.slice(0, 3).map(n => (n.target || []).join(' ').slice(0, 100))}));
          f.remove();
          const g = await frame(url, 320);
          p.width_at_320 = g.contentDocument ? g.contentDocument.documentElement.scrollWidth : null;
          g.remove();
        } catch (e) { p.error = String(e.message || e).slice(0, 160); }
        pages.push(p);
      }
    }

    // 8. What the page source shows: plugins, theme and the WordPress version (names only).
    const h = document.documentElement.outerHTML, uniq = a => [...new Set(a)];
    const source = {
      plugins: uniq([...h.matchAll(/wp-content\/plugins\/([a-z0-9_-]+)/gi)].map(m => m[1].toLowerCase())),
      themes: uniq([...h.matchAll(/wp-content\/themes\/([a-z0-9_-]+)/gi)].map(m => m[1].toLowerCase())),
      generator: [...document.querySelectorAll('meta[name=generator]')].map(m => m.content),
    };

    const out = {collector: 'collect_public_lists.js 1.10.0', site: {url: location.origin, title: document.title},
                 collected: new Date().toISOString(), crawl_delay_ms: delay, lists, counts, notes, items, media, storage,
                 sitemap, live_links: [...live], menus_read_on: menusReadOn, link_tests: tests, pages, source};
    job.json = JSON.stringify(out);
    const a = document.createElement('a');
    a.download = host + ' public-lists.json';
    if (OPTIONS.download) {
      a.href = URL.createObjectURL(new Blob([job.json], {type: 'application/json'}));
      document.body.appendChild(a); a.click(); a.remove();
    }
    Object.assign(progress, {step: 'saved ' + a.download, done: true, bytes: job.json.length, parts: Math.ceil(job.json.length / 90000),
      lists, media: media.length, sitemap_urls: sitemap ? sitemap.urls.length : 0, menus_read: menusReadOn.length,
      links_tested: Object.keys(tests).length, links_failing: Object.values(tests).filter(x => !(typeof x.status === 'number' && x.status < 400)).length,
      pages: pages.map(p => p.url + ': ' + (p.error || (p.axe || []).length + ' axe rules failed')), notes});
  }
  run().catch(e => Object.assign(progress, {step: 'stopped', error: String(e.message || e), done: true}));
  return 'Started. Read JSON.stringify(window.__wpAudit.progress) until done is true.';
})()
