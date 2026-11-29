#!/usr/bin/env node
/* Pictures of a .glb model as the app shows it (the game kit's three.js, NoemaGame.three(...).model), for the learner to review
   before it is approved (model_new.py, docs/INTERACTIVE_GAMEKIT.md "Models"):
     node model_preview.js MODEL.glb OUT_DIR
   → OUT_DIR/sheet.png (front, side, top and a view from above at an angle; then each animation clip at 0, ¼, ½, ¾ of its length),
     OUT_DIR/view-*.png and OUT_DIR/info.json ({size: [x, y, z] metres, clips: [{name, duration}], meshes, triangles}).
   Needs Playwright (Chromium). The kits: activity_host/gamekit/ in the skill, engine/vendor/gamekit/1/ in the repository. */
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const [glbPath, outDir] = process.argv.slice(2);
if (!glbPath || !outDir) { console.log('usage: node model_preview.js MODEL.glb OUT_DIR'); process.exit(1); }
const HERE = __dirname;
const kitDir = [path.join(HERE, 'activity_host', 'gamekit'), path.join(HERE, '..', '..', '..', 'engine', 'vendor', 'gamekit', '1')].find(d => fs.existsSync(path.join(d, 'kit-three.js')));
if (!kitDir) { console.log('✗ the game kits are missing (activity_host/gamekit)'); process.exit(2); }
const kit = n => { const c = { window: {} }; vm.runInNewContext(fs.readFileSync(path.join(kitDir, `kit-${n}.js`), 'utf8'), c); return c.window.NoemaGameKits[n].js; };
const inl = s => s.replace(/<\/script/gi, '<\\/script').replace(/<!--/g, '<\\x21--');
let playwright;
try { playwright = require('playwright'); } catch (e) { console.log('✗ Playwright is needed (npm i playwright)'); process.exit(2); }

(async () => {
  const glb = fs.readFileSync(glbPath).toString('base64');
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;background:#f2f1ec;font-family:system-ui}#c{display:block}</style>
<script type="application/x-noema-glb" id="noema-model-m">${glb}</script>
<script>${inl(kit('three'))}</script><script>${inl(kit('game'))}</script></head><body><div style="width:480px"><canvas id="c"></canvas></div><canvas id="sheet"></canvas></body></html>`;
  const browser = await playwright.chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1000, height: 800 }, deviceScaleFactor: 1 });
  const errs = [];
  page.on('pageerror', e => errs.push(e.message));
  await page.setContent(html);
  const info = await page.evaluate(async () => {
    const W = NoemaGame.three(document.getElementById('c'), { aspect: 0.75, maxHeight: 360 });
    if (!W) return { error: 'no WebGL here' };
    const T = W.THREE, M = await W.model('m');
    const box = new T.Box3().setFromObject(M.scene), size = box.getSize(new T.Vector3()), mid = box.getCenter(new T.Vector3());
    const R = Math.max(size.x, size.y, size.z) * 1.6 || 1;
    let meshes = 0, tris = 0;
    M.scene.traverse(o => { if (o.isMesh) { meshes++; const g = o.geometry; tris += (g.index ? g.index.count : g.attributes.position.count) / 3; } });
    W.target.copy(mid);
    const shots = [];
    const shot = (label, eye) => { W.camera.position.set(mid.x + eye[0] * R, mid.y + eye[1] * R, mid.z + eye[2] * R); W.camera.up.set(0, 1, 0); if (Math.abs(eye[1]) > 0.99) W.camera.up.set(0, 0, -1); W.camera.lookAt(mid); W.render(); shots.push({ label, url: W.renderer.domElement.toDataURL('image/png') }); };
    const views = [['front', [0, 0, 1]], ['side', [1, 0, 0]], ['top', [0, 1, 0.0001]], ['angle', [0.62, 0.5, 0.62]]];
    views.forEach(v => shot(v[0], v[1]));
    const clips = (M.gltf.animations || []).map(c => ({ name: c.name, duration: c.duration }));
    const rows = [shots.slice()];
    for (const c of M.gltf.animations || []) {
      const a = M.mixer.clipAction(c); M.mixer.stopAllAction(); a.play();
      const row = [];
      for (const f of [0, 0.25, 0.5, 0.75]) { M.mixer.setTime(f * c.duration); W.camera.position.set(mid.x + 0.62 * R, mid.y + 0.5 * R, mid.z + 0.62 * R); W.camera.up.set(0, 1, 0); W.camera.lookAt(mid); W.render(); row.push({ label: `${c.name} ${Math.round(f * 100)} %`, url: W.renderer.domElement.toDataURL('image/png') }); }
      rows.push(row);
    }
    // one sheet: a row of views, then a row per clip
    const imgs = await Promise.all(rows.flat().map(s => new Promise(res => { const i = new Image(); i.onload = () => res(i); i.src = s.url; })));
    const w = imgs[0].width, h = imgs[0].height, sh = document.getElementById('sheet');
    sh.width = w * 4; sh.height = (h + 22) * rows.length;
    const g = sh.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, sh.width, sh.height); g.font = '14px system-ui'; g.fillStyle = '#222';
    let k = 0;
    rows.forEach((row, r) => row.forEach((s, c) => { g.drawImage(imgs[k++], c * w, r * (h + 22) + 22); g.fillText(s.label, c * w + 8, r * (h + 22) + 16); }));
    return { size: [size.x, size.y, size.z].map(v => Math.round(v * 1000) / 1000), clips, meshes, triangles: Math.round(tris), views: shots, sheet: sh.toDataURL('image/png') };
  });
  await browser.close();
  if (info.error || errs.length) { console.log('✗ ' + (info.error || errs.join('; '))); process.exit(1); }
  fs.mkdirSync(outDir, { recursive: true });
  const png = u => Buffer.from(u.split(',')[1], 'base64');
  fs.writeFileSync(path.join(outDir, 'sheet.png'), png(info.sheet));
  for (const v of info.views) fs.writeFileSync(path.join(outDir, `view-${v.label}.png`), png(v.url));
  const meta = { size: info.size, clips: info.clips, meshes: info.meshes, triangles: info.triangles };
  fs.writeFileSync(path.join(outDir, 'info.json'), JSON.stringify(meta, null, 1));
  console.log(`✓ pictures: ${path.join(outDir, 'sheet.png')} (size ${info.size.join(' × ')} m, ${info.meshes} meshes, ${meta.triangles} triangles, clips: ${info.clips.map(c => c.name).join(', ') || 'none'})`);
})().catch(e => { console.log('✗ ' + (e && e.message || e)); process.exit(1); });
