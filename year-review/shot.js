const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + __dirname + '/index.html');
  await p.evaluate(() => document.fonts.ready);
  const ts = process.argv.slice(2).map(Number);
  for (const t of ts) { await p.evaluate(t => render(t), t); await p.screenshot({ path: `frames/s_${t}.png` }); }
  await b.close();
})();
