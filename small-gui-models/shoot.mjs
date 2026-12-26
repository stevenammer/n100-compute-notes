import { chromium } from 'playwright';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const root = './ammerland/app', types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => { let p = path.join(root, decodeURIComponent(q.url.split(/[?#]/)[0])); if (p.endsWith('/')) p += 'index.html';
  fs.readFile(p, (e, b) => { r.writeHead(e ? 404 : 200, { 'content-type': types[path.extname(p)] || 'application/octet-stream' }); r.end(e ? '' : b); }); }).listen(0);
const b = await chromium.launch(), page = await b.newPage({ viewport: { width: 412, height: 892 } }); const tasks = [];
for (const u of ['typing', 'study', 'reading', 'slime-maker', 'shop', 'room', 'parent', 'schedule', 'dress-to-impress', 'fidget-trade', 'coloring', 'how-spell', 'nova', 'talk-practice', 'hide-and-seek', 'minecraft']) {
  const res = await page.goto(`http://127.0.0.1:${srv.address().port}/${u}/index.html`).catch(() => null); if (!res || res.status() !== 200) continue;
  await page.waitForTimeout(1500);
  const els = await page.$$eval('button, a[href], [role=button]', (ns) => ns.map((n) => { const r = n.getBoundingClientRect(), t = (n.innerText || n.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ');
    const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return { t, x: r.x, y: r.y, w: r.width, h: r.height, ok: r.width > 20 && r.height > 20 && r.y >= 0 && r.bottom <= innerHeight && r.x >= 0 && r.right <= innerWidth && (top === n || n.contains(top)) }; }));
  const good = els.filter((e) => e.ok && e.t.length > 1 && e.t.length < 40 && els.filter((o) => o.t === e.t).length === 1).slice(0, 4);
  if (!good.length) continue;
  await page.screenshot({ path: `shots/${u}.png` });
  for (const e of good) tasks.push({ image: `${u}.png`, task: `Tap the "${e.t}" button.`, box: [e.x / 412 * 1000, e.y / 892 * 1000, (e.x + e.w) / 412 * 1000, (e.y + e.h) / 892 * 1000].map(Math.round) });
}
fs.writeFileSync('shots/tasks.json', JSON.stringify(tasks, null, 1)); console.log(tasks.length, 'tasks on', new Set(tasks.map((t) => t.image)).size, 'screens'); await b.close(); srv.close();
