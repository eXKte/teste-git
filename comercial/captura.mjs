// Grava os sites publicados quadro a quadro (60 fps exatos), com o relógio da página sob controle.
// uso: node captura.mjs <capa|dany|danyfim|easy|easyfim|mergulho|nucleo>   ->   quadros/<cena>/*
import { createRequire } from 'node:module';
import { mkdirSync, writeFileSync } from 'node:fs';
const { chromium } = createRequire('/')('playwright');

const cena = process.argv[2], pasta = new URL(`quadros/${cena}/`, import.meta.url).pathname;
mkdirSync(pasta, { recursive: true });
const DANY = 'https://dany-magazine.vercel.app/', EASY = 'https://easytech-df.vercel.app/', NUCLEO = 'https://nucleo-estudio-beta.vercel.app/?lang=pt';
const SITE = { capa: DANY, dany: DANY, danyfim: DANY, easy: EASY, easyfim: EASY }[cena] ?? NUCLEO;
const TELAS = { capa: [432, 768, 3], dany: [432, 900, 2], danyfim: [432, 900, 2], easy: [432, 768, 2.5], easyfim: [432, 900, 2], mergulho: [432, 768, 2.5], nucleo: [432, 900, 2] };
const [width, height, deviceScaleFactor] = TELAS[cena];

const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width, height }, deviceScaleFactor, isMobile: true, hasTouch: true, locale: 'pt-BR', bypassCSP: cena === 'capa' || cena === 'easy' });

// Relógio: corre normal até __congela(); depois só anda com __passo(ms).
await p.addInitScript(() => {
  const raf = window.requestAnimationFrame.bind(window), agora = performance.now.bind(performance), base = Date.now();
  let t = 0, id = 1, solto = true, ult = agora(); const quadros = new Map(), timers = new Map();
  const anda = dt => {
    t += dt;
    for (const [k, x] of [...timers]) if (x.em <= t && timers.has(k)) {
      x.cada == null ? timers.delete(k) : x.em = t + Math.max(x.cada, 1); x.f(...x.a);
    }
    const fila = [...quadros]; quadros.clear(); for (const [, f] of fila) f(t);
  };
  const laco = () => { if (!solto) return; const n = agora(); anda(n - ult); ult = n; raf(laco); }; raf(laco);
  performance.now = () => t; Date.now = () => base + t;
  window.requestAnimationFrame = f => (quadros.set(++id, f), id);
  window.cancelAnimationFrame = i => quadros.delete(i);
  window.setTimeout = (f, ms = 0, ...a) => (timers.set(++id, { f, a, em: t + ms }), id);
  window.setInterval = (f, ms = 0, ...a) => (timers.set(++id, { f, a, em: t + ms, cada: ms }), id);
  window.clearTimeout = window.clearInterval = i => timers.delete(i);
  window.__congela = () => { solto = false; };
  window.__passo = dt => {
    anda(dt);
    for (const a of document.getAnimations()) { if (a.playState === 'running') a.pause(); if (a.playState === 'paused') a.currentTime += dt; }
  };
});
// O site baixa a resolução do 3D no celular para poupar bateria; aqui queremos nitidez.
await p.route('**/js/cena.js', async r => {
  const resp = await r.fetch(), s = await resp.text();
  const n = s.replace('let DPR=Math.min(DPRmax,celular?1:1.25)', 'let DPR=2').replace('if(media>18.4)', 'if(false)').replace('antialias:!celular', 'antialias:true');
  if (!n.includes('let DPR=2')) throw Error('cena.js mudou: ajuste a troca de resolução');
  await r.fulfill({ response: resp, body: n });
});
await p.route('**/easytech-3d.js', async r => {
  const resp = await r.fetch(), s = await resp.text(), n = s.replace(/Math\.min\(globalThis\.devicePixelRatio\|\|1,\w+\)/, '2');
  if (n === s) throw Error('easytech-3d.js mudou: ajuste a troca de resolução');
  await r.fulfill({ response: resp, body: n });
});

await p.goto(SITE, { waitUntil: 'load', timeout: 60000 });
await p.evaluate(() => document.fonts.ready);
await p.waitForTimeout(6000);

const F = 1000 / 60;
const grava = async (n, antes = async () => {}, passo = () => F) => {
  for (let i = 0; i < n; i++) {
    await antes(i); await p.evaluate(dt => window.__passo(dt), passo(i));
    await p.screenshot({ path: `${pasta}${String(i).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 93 });
    if (i % 60 === 0) console.log(cena, i, '/', n);
  }
};
const rolaPara = v => p.evaluate(v => scrollTo({ top: v, behavior: 'instant' }), v);
const suave = x => (x = Math.min(1, Math.max(0, x)), x * x * x * (x * (6 * x - 15) + 10));

if (cena === 'capa') {
  await p.addStyleTag({ content: `html,body,*{background-color:transparent}
    body *{visibility:hidden!important;animation:none!important}
    .capa{rotate:0deg!important;perspective:none!important}
    body.f .capa__frente,body.f .capa__frente *,body.e .capa__espiral,body.p .capa__folhas{visibility:visible!important}
    html,body,.capa-palco,.mesa{background:none!important}
    .capa__frente{background-color:var(--c-margem)!important;box-shadow:none!important}.capa__folhas{background-color:var(--c-papel)!important}` });
  await p.waitForTimeout(300);
  const c = await p.locator('.capa').boundingBox();
  const clip = { x: Math.max(0, c.x - 12), y: c.y - 6, width: c.width + 24, height: c.height + 12 };
  for (const [k, nome] of [['f', 'frente'], ['e', 'espiral'], ['p', 'folhas']]) {
    await p.evaluate(k => { document.body.className = k; }, k);
    await p.screenshot({ path: `${pasta}${nome}.png`, omitBackground: true, clip });
  }
}

if (cena === 'dany') {
  const toques = [];
  const y = sel => p.evaluate(s => document.querySelector(s).getBoundingClientRect().top + scrollY, sel);
  const toca = async (i, loc) => {
    const r = await loc.boundingBox(); toques.push([i, r.x + r.width / 2, r.y + r.height / 2]); await loc.evaluate(e => e.click());
  };
  // aquece as animações de entrada passando pela página inteira
  const total = await p.evaluate(() => document.documentElement.scrollHeight);
  for (let s = 0; s < total; s += 600) { await p.evaluate(v => scrollTo(0, v), s); await p.waitForTimeout(150); }
  const make = p.locator('[aria-controls="gaveta-maquiagem"]');
  const y0 = await y('#gaveteiro') - 90;
  await rolaPara(y0); await p.waitForTimeout(1200);
  await p.evaluate(() => window.__congela());
  let de = y0, ate = y0, ini = 0, dur = 1;
  const rola = (i, alvo, d) => { de = ate; ate = alvo; ini = i; dur = d; };
  const itens = p.locator('#gaveta-maquiagem .add');
  await grava(200, async i => {
    if (i === 30) await toca(i, make);
    if (i === 46) rola(i, await y('#gaveta-maquiagem') - 150, 26);
    if (i === 75) await toca(i, itens.nth(0));
    if (i === 90) await toca(i, itens.nth(1));
    if (i === 105) await toca(i, itens.nth(2));
    if (i === 135) await toca(i, p.getByRole('button', { name: /minha lista/i }).locator('visible=true').first());
    if (i >= ini && i <= ini + dur && ini) await rolaPara(de + (ate - de) * suave((i - ini) / dur));
  });
  writeFileSync(`${pasta}toques.json`, JSON.stringify(toques));
}

if (cena === 'danyfim' || cena === 'easyfim') {
  await p.evaluate(() => window.__congela());
  await grava(150, i => rolaPara(620 * suave((i - 20) / 130)));
}

if (cena === 'easy') {
  // no celular o cartão da OS cobre o topo do gabinete; aqui o PC precisa aparecer inteiro
  await p.addStyleTag({ content: '.renascer-texto,.zap-flutua{visibility:hidden!important}.renascer-3d{top:30%!important;bottom:3%!important}' });
  const [topo, alt] = await p.evaluate(() => { const e = document.querySelector('.cena-renascer'); return [e.getBoundingClientRect().top + scrollY, e.offsetHeight - innerHeight]; });
  await rolaPara(topo + 4); await p.waitForTimeout(6000);
  await p.evaluate(() => window.__congela());
  await grava(230, i => rolaPara(topo + 4 + (alt - 8) * Math.min(1, Math.max(0, (i - 40) / 145))));
}

if (cena === 'mergulho') {
  await p.evaluate(() => window.__congela());
  // depois do toque o tempo corre 1,25x para o clarão cair na batida
  await grava(330, async i => { if (i === 90) await p.evaluate(() => document.querySelector('.rolar').click()); }, i => i < 90 ? F : F * 1.25);
}

if (cena === 'nucleo') {
  const alvo = await p.evaluate(() => { const e = [...document.querySelectorAll('h2,h3')].find(e => /games/i.test(e.textContent)); return e.getBoundingClientRect().top + scrollY - 420; });
  await p.evaluate(v => (window.__lenis ? __lenis.scrollTo(v, { immediate: true, force: true }) : scrollTo(0, v)), alvo);
  await p.waitForTimeout(3000); await p.evaluate(() => window.__congela());
  const total = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  console.log('alvo', alvo, 'total', total);
  await grava(210, async i => p.evaluate(v => (window.__lenis ? __lenis.scrollTo(v, { immediate: true, force: true }) : scrollTo(0, v)), alvo + 2300 * suave(i / 200)));
}
await b.close();
