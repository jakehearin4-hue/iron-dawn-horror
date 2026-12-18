// node render.js job.json  -> writes JPEG frames for each scene span
// job: {fps, outDir, scenes:[{name, seed, start, end}]}  frame i covers time i/fps
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const RW = job.width || 1080, RH = job.height || 1920;
  const page = await browser.newPage({ viewport: { width: RW, height: RH } });
  page.on('console', m => { if (m.type() === 'error') console.error('page:', m.text()); });
  page.on('pageerror', e => console.error('pageerror:', e.message));
  await page.goto('file://' + path.join(__dirname, 'page.html'));
  await page.evaluate(([w, h]) => { window.RW = w; window.RH = h; const c = document.getElementById('c'); c.width = w; c.height = h; }, [RW, RH]);
  await page.addScriptTag({ path: path.join(__dirname, 'node_modules/three/build/three.min.js') });
  await page.addScriptTag({ path: path.join(__dirname, 'scenes.js') });
  fs.mkdirSync(job.outDir, { recursive: true });
  const total = Math.ceil(job.scenes[job.scenes.length - 1].end * job.fps);
  let cur = -1, t0 = Date.now();
  for (let i = 0; i < total; i++) {
    const t = i / job.fps;
    let si = job.scenes.findIndex(s => t >= s.start && t < s.end); if (si < 0) si = job.scenes.length - 1;
    const sc = job.scenes[si];
    if (si !== cur) {
      await page.evaluate(([n, s]) => window.setupScene(n, s), [sc.name, sc.seed]);
      // warm up so particles/animation state starts settled
      await page.evaluate((d) => window.drawFrame(0, d), sc.end - sc.start);
      cur = si;
    }
    const data = await page.evaluate(([lt, d]) => { window.drawFrame(lt, d); return document.getElementById('c').toDataURL('image/jpeg', 0.92); }, [t - sc.start, sc.end - sc.start]);
    fs.writeFileSync(path.join(job.outDir, `f${String(i).padStart(5, '0')}.jpg`), Buffer.from(data.split(',')[1], 'base64'));
    if (i % 150 === 0) console.log(`3d frame ${i}/${total} (${((Date.now() - t0) / 1000 / (i + 1)).toFixed(2)}s/frame)`);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
