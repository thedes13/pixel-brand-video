const { chromium } = require('playwright');
const FPS=30, W=+process.argv[2], K=+process.argv[3];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + __dirname + '/index.html');
  await p.evaluate(() => document.fonts.ready);
  const total = Math.round(45*FPS);
  for (let f=K; f<total; f+=W) {
    await p.evaluate(t => render(t), f/FPS);
    await p.screenshot({ path: `frames/f_${String(f).padStart(4,'0')}.jpg`, type:'jpeg', quality:92 });
  }
  await b.close();
})();
