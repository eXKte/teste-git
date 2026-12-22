"""Comercial de 20 s dos sites, 1080x1920 a 60 fps, desenhado quadro a quadro em Python (Skia).

  python comercial.py              gera comercial.mp4
  python comercial.py 90 560 ...   gera só esses quadros em quadros/teste_N.jpg
Requer: pip install skia-python numpy; ffmpeg; libegl1 (apt).
Antes: node captura.mjs capa|dany|danyfim|easy|easyfim|mergulho
"""
import json
import math
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Process
from pathlib import Path

import numpy as np
import skia

import trilha

AQUI = Path(__file__).parent
Q = AQUI / 'quadros'
L, A, FPS, TOTAL = 1080, 1920, 60, 1200
VINHO, ROSA, PAPEL, PAUTA, NOITE = 0xFF8C2552, 0xFFD23F77, 0xFFFFF9F2, 0xFFF7BFD3, 0xFF05060F
BURACO = (740, 292)                       # centro do buraco negro na gravação do NÚCLEO
SUAVE = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


# ---------- ferramentas ----------
def sst(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)
def sai(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return 1 - (1 - x) ** 4
def mola(a, x, d=26): x = max(0, (x - a) / d); return 1 - math.exp(-6 * x) * math.cos(7.5 * x) if x else 0
def mix(a, b, t): return a + (b - a) * t


def tinta(cor=0xFFFFFFFF, alfa=1.0, **k):
    p = skia.Paint(AntiAlias=True, **k); p.setColor(cor); p.setAlphaf(p.getAlphaf() * max(0, min(1, alfa))); return p


@lru_cache(16)
def abre(nome): return skia.Image.open(str(Q / nome)).makeRasterImage()


@lru_cache(8)
def quadro(cena, i): return abre(f'{cena}/{max(0, i):04d}.jpg')


@lru_cache(None)
def fonte(nome, tam, peso=700):
    tipo = skia.Typeface.MakeFromFile(str(AQUI / f'fontes/{nome}.ttf'))
    f = skia.Font(tipo, tam); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); return f


def texto(c, linhas, f, x, y, t, cor, sai_em=1e9, passo=5, alinha=.5, entre=.98, gira=0):
    """Cada palavra sobe com mola a partir do quadro t; em sai_em o bloco some para cima."""
    n = 0; some = sst(sai_em, sai_em + 9, t)
    if some >= 1: return
    for j, linha in enumerate(linhas):
        px = x - alinha * f.measureText(linha)
        py = y + j * f.getSize() * entre
        for w in linha.split(' '):
            m = mola(n * passo, t); n += 1
            if m > 0:
                c.save(); c.translate(px, py + (1 - m) * f.getSize() * .7 - some * 60); c.rotate((1 - m) * 9 + gira)
                c.drawString(w, 0, 0, f, tinta(cor, min(1, m * 1.6) * (1 - some))); c.restore()
            px += f.measureText(w + ' ')


def bloco(c, linhas, y, t, cores, sai_em=1e9, passo=7, larg=928, pulo=.7):
    """Título em bloco: cada linha é ajustada para ocupar a mesma largura; y é o topo."""
    some = sst(sai_em, sai_em + 10, t)
    if some >= 1: return
    for j, linha in enumerate(linhas):
        f = fonte('Syne', 100); e = larg / f.measureText(linha); alt = 70 * e
        y += alt; m = mola(j * passo, t, 22)
        if m > 0:
            c.save(); c.translate(L / 2, y - alt / 2 - some * 70 + (1 - m) * alt * pulo); c.scale(e * mix(1.25, 1, m), e * mix(1.25, 1, m))
            c.drawString(linha, -larg / e / 2, 35, f, tinta(cores[j % len(cores)], min(1, m * 1.6) * (1 - some))); c.restore()
        y += 34 + (24 if j + 1 < len(linhas) and any(k in linhas[j + 1] for k in 'ÃÉÊ') else 0)


def etiqueta(c, txt, x, y, t, fim, cor=VINHO, letra=PAPEL, gira=-2.5):
    """Legenda em fita adesiva: estica da esquerda para a direita."""
    m, s = mola(0, t, 22), sst(fim, fim + 8, t)
    if m <= 0 or s >= 1: return
    f = fonte('Fredoka', 74); larg = f.measureText(txt) + 84; cabe = min(1, 960 / larg)
    c.save(); c.translate(x, y - s * 50); c.rotate(gira + (1 - m) * 6); c.scale(max(.01, m) * cabe, mix(.7, 1, m) * cabe)
    r = skia.Rect.MakeXYWH(-larg / 2, -66, larg, 124)
    c.drawRoundRect(r.makeOffset(0, 12), 26, 26, tinta(0xFF5E1838, .35 * (1 - s), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 12)))
    c.drawRoundRect(r, 26, 26, tinta(cor, 1 - s)); c.drawString(txt, -larg / 2 + 42, 22, f, tinta(letra, 1 - s)); c.restore()


def plano(cx, cy, esc=1.0, rx=0.0, ry=0.0, rz=0.0, eixo=(0, 0), d=2400):
    """Matriz de um plano girado em 3D. `eixo` é o ponto do plano que fica em (cx, cy)."""
    a, b, g = map(math.radians, (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    R = Z @ X @ Y * esc
    ox, oy = cx - L / 2, cy - A / 2
    H = np.array([[R[0, 0], R[0, 1], ox], [R[1, 0], R[1, 1], oy], [R[2, 0] / d, R[2, 1] / d, 1]])
    H = np.array([[1, 0, L / 2], [0, 1, A / 2], [0, 0, 1]]) @ H @ np.array([[1, 0, -eixo[0]], [0, 1, -eixo[1]], [0, 0, 1]])
    return skia.Matrix(list((H / H[2, 2]).flatten()))


def degrade(c, x, y, raio, cor, alfa):
    r, g, b = (cor >> 16) & 255, (cor >> 8) & 255, cor & 255
    cores = [skia.Color(r, g, b, int(255 * alfa * k)) for k in (1, .45, .12, 0)]
    c.drawRect(skia.Rect(L, A), skia.Paint(Dither=True, Shader=skia.GradientShader.MakeRadial((x, y), raio, cores, [0, .35, .7, 1])))


def celular(c, img, m, toques=(), i=0, brilho=0.0, alfa=1.0, corte=1.0):
    """Celular com a tela `img` (corte=1 preenche a tela, corte=0 mostra a largura toda); origem no centro do aparelho, tela com 640 de largura."""
    W, H, r = 640, 1333, 74
    c.save(); c.concat(m)
    if alfa < 1: c.saveLayerAlpha(None, int(alfa * 255))
    corpo = skia.Rect.MakeXYWH(-W / 2 - 18, -H / 2 - 18, W + 36, H + 36)
    c.drawRoundRect(corpo.makeOffset(0, 46), 90, 90, tinta(0xFF000000, .42, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 44)))
    c.drawRoundRect(corpo, 90, 90, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear([(-W / 2, -H / 2), (W / 2, H / 2)], [0xFF6A6470, 0xFF17141C, 0xFF3D3845])))
    c.drawRoundRect(corpo.makeInset(5, 5), 86, 86, tinta(0xFF0B0A0F))
    tela = skia.Rect.MakeXYWH(-W / 2, -H / 2, W, H)
    c.save(); c.clipRRect(skia.RRect.MakeRectXY(tela, r, r), True)
    e = mix(W / img.width(), max(W / img.width(), H / img.height()), corte); w, h = img.width() * e, img.height() * e
    c.drawRect(tela, tinta(NOITE)); c.drawImageRect(img, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), SUAVE)
    for q, tx, ty in toques:
        k = (i - q + 5) / 26
        if 0 < k < 1:
            px, py = -W / 2 + tx * W / 432, -H / 2 + ty * W / 432
            c.drawCircle(px, py, 26 + 62 * sai(0, 1, k), tinta(VINHO, (1 - k) * .9, Style=skia.Paint.kStroke_Style, StrokeWidth=9 * (1 - k) + 1))
            c.drawCircle(px, py, 30, tinta(VINHO, .45 * (1 - k)))
    if brilho:
        c.drawRect(tela, skia.Paint(Shader=skia.GradientShader.MakeLinear([(-W, -H / 2), (W, H / 2)], [0x00FFFFFF, skia.Color(255, 255, 255, int(brilho * 255)), 0x00FFFFFF], [.3, .5, .62])))
    c.restore()
    if alfa < 1: c.restore()
    c.restore()


# ---------- cenas ----------
def cena_caderno(c, f):
    """0-2,5 s: o gancho, e a capa real do site abrindo com os desenhos saltando."""
    c.clear(0xFFF9E1EA)
    for y in range(0, A, 40):
        for x in range(0, L, 40): c.drawCircle(x + 20, y + 20 - f * .3 % 40, 2.4, tinta(0xFFEFC3D3))
    degrade(c, 540, 1250, 1100, 0xFFFFFF, .7)
    abrindo = sst(54, 112, f)
    zoom = sst(98, 150, f) ** 2
    frente, espiral, folhas = (abre(f'capa/{n}.png') for n in ('frente', 'espiral', 'folhas'))
    eixo = (37, 530)
    esc = (.86 + .05 * f / 60 + .05 * math.exp(-f / 6)) * (1 + 5.5 * zoom)
    x = mix(540 - 583 * .87, 150, abrindo) - 1900 * zoom
    y = 1345 + 16 * math.sin(f / 15) - 60 * abrindo + 20 * math.exp(-f / 9) * math.cos(f * 1.3)
    giro = dict(rx=mix(16, 6, abrindo), rz=mix(-6 + 3 * math.sin(f / 18), 0, abrindo))
    balanco = mix(-20 + 13 * math.sin(f / 20), 0, abrindo)
    base = plano(x, y, esc, ry=balanco, eixo=eixo, **giro)
    c.save(); c.concat(base)
    c.drawRoundRect(skia.Rect.MakeXYWH(50, 70, 1150, 1000), 50, 50, tinta(0xFF5E1838, .4, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 40)))
    c.drawImage(folhas, 0, 0, SUAVE)
    c.drawRoundRect(skia.Rect.MakeXYWH(60, 32, 1140, 990), 30, 30, tinta(0xFF5E1838, .3 * math.sin(math.pi * abrindo)))
    c.restore()
    ang = balanco + 172 * abrindo
    if zoom < .9:
        c.save(); c.concat(plano(x, y, esc, ry=ang, eixo=eixo, **giro))
        verso = ang > 90
        c.drawImage(frente, 0, 0, SUAVE, skia.Paint(ColorFilter=skia.ColorFilters.Blend(0xFFB93468, skia.BlendMode.kSrcIn)) if verso else None)
        c.restore()
        c.save(); c.concat(base); c.drawImage(espiral, 0, 0, SUAVE); c.restore()
    # o quadro 0 já traz a frase inteira: é a capa do vídeo
    bloco(c, ['ISTO', 'NÃO É', 'UM SITE.'], 236, f + 60, (VINHO, ROSA, VINHO), 114)
    # quando a capa vira, os desenhos do site saltam de dentro do caderno
    for k in range(7):
        im = abre(f'capa/objeto{k}.png'); v = sai(68 + k * 2, 122 + k * 2, f); a = (-3.4, -2.95, -.25, .1, .5, 1.3, 2.2)[k]
        r = 120 + 1150 * v; e = mix(0, 1.7, v) * 200 / im.width()
        if 0 < v < 1:
            c.save(); c.translate(600 + r * math.cos(a), 1330 + r * math.sin(a) + 500 * v * v); c.rotate((k % 2 * 2 - 1) * 260 * v); c.scale(e, e)
            c.drawImage(im, -im.width() / 2, -im.height() / 2, SUAVE); c.restore()
    texto(c, ['É um caderno.'], fonte('Caveat', 196), 540, 500, f - 58, VINHO, 74, passo=5)
    if zoom: c.drawColor(skia.Color(255, 249, 242, int(255 * sst(134, 149, f))))


def cena_dany(c, f):
    """2,5-5,5 s: o site da Dany em uso, sobre a folha do caderno."""
    i = f - 150
    c.clear(PAPEL)
    desce = i * .8
    for y in range(-1, 26): c.drawLine(0, y * 78 + 40 - desce % 78, L, y * 78 + 40 - desce % 78, tinta(PAUTA, sst(0, 20, i), StrokeWidth=3))
    c.drawLine(112, 0, 112, A, tinta(ROSA, sst(0, 20, i), StrokeWidth=5))
    m = mola(-1, i, 46)
    perto, lista = sst(62, 78, i) * (1 - sst(116, 134, i)), sst(130, 154, i)
    esc = 1.0 + .22 * perto + .1 * lista
    x = 540 + 14 * math.sin(i / 38); y = 1180 + 130 * perto - 140 * lista + (1 - m) * 1500
    celular(c, quadro('dany', min(i, 199)), plano(x, y, esc, rx=5 * (1 - lista), ry=mix(13 * math.cos(i / 48), 0, max(lista, perto)), rz=-3 * (1 - lista) * (1 - perto)),
            json.loads((Q / 'dany/toques.json').read_text()), i)
    etiqueta(c, 'Abre a gaveta…', 540, 300, i - 12, 46, gira=2)
    etiqueta(c, '…anota na lista…', 540, 300, i - 66, 58, ROSA, gira=-2)
    etiqueta(c, '…e o pedido cai no Zap.', 540, 300, i - 132, 99, gira=2)


def cena_easy(c, f):
    """5,5-9 s: a página do caderno vira e revela a bancada da EasyTech."""
    i = f - 330
    img = quadro('easy', min(i, 229))
    e = 1 + .05 * math.exp(-i / 9) + .04 * sst(60, 210, i)
    c.save(); c.translate(540, 1300); c.scale(e, e); c.translate(-540, -1300); c.drawImageRect(img, skia.Rect(L, A), SUAVE); c.restore()
    c.drawColor(skia.Color(18, 22, 28, int(225 * (1 - sst(46, 62, i)))))
    bloco(c, ['ISTO', 'TAMBÉM', 'NÃO.'], 600, i - 4, (0xFFF4EFE4, 0xFFF4EFE4, 0xFFFF3B30), 44, passo=6)
    etiqueta(c, 'É uma bancada.', 540, 440, i - 56, 66, 0xFFD0110F, 0xFFFFFFFF, gira=-2)
    etiqueta(c, 'O cliente vê o PC renascer.', 540, 440, i - 134, 99, 0xFFD0110F, 0xFFFFFFFF, gira=2)
    if i < 20:
        s = skia.Surface(L, A); cena_dany(s.getCanvas(), f); k = sst(-3, 20, i)
        c.save(); c.concat(plano(0, 960, 1, ry=100 * k, rz=-5 * k, eixo=(0, 960), d=3600))
        c.drawImage(s.makeImageSnapshot(), 0, 0, SUAVE); c.restore()


def suga(c, img, t):
    """A imagem inteira vira uma malha que espirala para dentro do buraco negro (a mesma ideia do site)."""
    nx, ny = 44, 78
    gx, gy = np.meshgrid(np.linspace(0, L, nx + 1), np.linspace(0, A, ny + 1))
    dx, dy = gx - BURACO[0], gy - BURACO[1]
    dist = np.hypot(dx, dy); atraso = dist / dist.max() * .42
    k = np.clip((t - atraso) / .58, 0, 1); k3 = k ** 2.6; ang = k ** 2 * 2.9
    r = 1 - k3
    px = BURACO[0] + (dx * np.cos(ang) - dy * np.sin(ang)) * r; py = BURACO[1] + (dx * np.sin(ang) + dy * np.cos(ang)) * r
    a = np.arange((ny + 1) * (nx + 1)).reshape(ny + 1, nx + 1)
    tri = np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], -1).reshape(-1)
    pts = lambda u, v: [skia.Point(float(p), float(q)) for p, q in zip(u.ravel(), v.ravel())]
    cor = (255 * np.clip((1 - k) * 3, 0, 1)).astype(int).ravel()
    luz = (255 * np.clip(1.1 - k * .8, 0, 1)).astype(int).ravel()
    v = skia.Vertices(skia.Vertices.kTriangles_VertexMode, pts(px, py), pts(gx, gy), [skia.Color(int(l), int(l), int(l), int(q)) for l, q in zip(luz, cor)], [int(n) for n in tri])
    c.drawVertices(v, skia.Paint(AntiAlias=True, Shader=img.makeShader(skia.TileMode.kClamp, skia.TileMode.kClamp, SUAVE)), skia.BlendMode.kModulate)


def cena_nucleo(c, f):
    """9-14,2 s: o mergulho real do site NÚCLEO, em tela cheia."""
    i = f - 540
    img = quadro('mergulho', f - 588)            # o clarão (quadro 222 da gravação) cai na pancada dos 13,5 s
    tremor = 16 * math.exp(-max(0, f - 600) / 7) * (f >= 600) + 22 * math.exp(-max(0, f - 810) / 9) * (f >= 810)
    e = 1 + tremor / 200 + .05 * sst(630, 810, f) * (f < 810)
    c.save(); c.translate(540 + tremor * math.sin(f * 2.1), 960 + tremor * math.cos(f * 1.7)); c.scale(e, e); c.translate(-540, -960)
    c.drawImageRect(img, skia.Rect(L, A), SUAVE); c.restore()
    # o texto do site só aparece depois da nossa frase
    v = 1 - sst(648, 668, f)
    if v: c.drawRect(skia.Rect(L, A), skia.Paint(Dither=True, Shader=skia.GradientShader.MakeLinear([(0, 560), (0, 1000)], [0x0005060F, skia.Color(5, 6, 15, int(238 * v))])))
    if i < 60:
        s = skia.Surface(L, A); cena_easy(s.getCanvas(), f); suga(c, s.makeImageSnapshot(), i / 60)
    bloco(c, ['NEM', 'ISTO.'], 700, f - 600, (0xFFFFFFFF,), 48, passo=8)
    texto(c, ['Um toque', 'e ele te engole.'], fonte('InstrumentSerif', 138), 540, 1370, f - 742, 0xFFFFFFFF, 54, passo=4)


def fundo_noite(c, f):
    c.clear(NOITE)
    for k, cor in enumerate((0x8A3FFC, 0xFF7A1A, 0xD23F77, 0x2F49FF)):
        a = f / 55 + k * math.pi / 2; degrade(c, 540 + 480 * math.cos(a), 1150 + 620 * math.sin(a), 900, cor, .34)


def cena_tres(c, f):
    """14,2-16 s: os três sites lado a lado e a revelação."""
    fundo_noite(c, f)
    i = f - 855
    junta = sst(0, 32, i); y = 1200 + 10 * math.sin(f / 30)
    for nome, lado, q in (('danyfim', -1, 12), ('easyfim', 1, 17)):
        m = mola(q, i, 34)
        celular(c, quadro(nome, min(149, max(0, i - 25))), plano(540 + lado * mix(900, 352, m), y + 40, .54, ry=-20 * lado, rz=4 * lado), brilho=.12)
    # NÚCLEO encolhe da tela cheia para o celular do meio
    celular(c, quadro('mergulho', f - 588), plano(540, mix(960, y - 20, junta), mix(1.6875, .6, junta), ry=6 * junta * math.sin(f / 20)), brilho=.12 * junta, corte=junta)
    bloco(c, ['SÃO SITES.'], 300, i - 16, (0xFFFFFFFF,))
    texto(c, ['Fomos nós que fizemos.'], fonte('InstrumentSerif', 104), 540, 520, i - 36, 0xFFF7BFD3, passo=4)


def pizza(c, t):
    c.save(); c.rotate(t * 1.1)
    for fora in (0, 1):                       # a pizza sem uma fatia; depois a fatia puxada
        c.save(); fatia = skia.Path(); fatia.moveTo(0, 0); fatia.arcTo(skia.Rect.MakeLTRB(-400, -400, 400, 400), 0, 45, False); fatia.close()
        c.clipPath(fatia, skia.ClipOp.kIntersect if fora else skia.ClipOp.kDifference, True)
        if fora: c.restore(); c.save(); p = 60 * sai(4, 16, t); c.translate(p * math.cos(.39), p * math.sin(.39)); c.clipPath(fatia, skia.ClipOp.kIntersect, True)
        for r, cor in ((300, 0xFFB8692B), (288, 0xFFE09A4A), (252, 0xFFC93A1E), (240, 0xFFFFCB52)): c.drawCircle(0, 0, r, tinta(cor))
        for k in range(8): c.drawLine(0, 0, 288 * math.cos(k * math.pi / 4), 288 * math.sin(k * math.pi / 4), tinta(0xFFD98F2E, StrokeWidth=5))
        for r, n, raio in ((178, 8, 36), (92, 4, 28)):
            for k in range(n):
                a = (k + .5) * 2 * math.pi / n; x, y = r * math.cos(a), r * math.sin(a)
                c.drawCircle(x, y, raio, tinta(0xFFB3261A)); c.drawCircle(x - 8, y - 8, 9, tinta(0xFFE4604A))
        c.restore()
    c.restore()


def barbearia(c, t):
    tubo = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-95, -250, 190, 500), 30, 30)
    c.save(); c.clipRRect(tubo, True); c.drawColor(0xFFFFFFFF)
    for k in range(-6, 8):
        y = k * 110 + t * 5 % 220
        faixa = skia.Path(); faixa.addPoly([skia.Point(-95, y), skia.Point(95, y - 120), skia.Point(95, y - 65), skia.Point(-95, y + 55)], True)
        c.drawPath(faixa, tinta((0xFFD8262C, 0xFF1D4FA0)[k % 2]))
    c.drawRect(skia.Rect.MakeXYWH(-95, -250, 190, 500), skia.Paint(Shader=skia.GradientShader.MakeLinear([(-95, 0), (95, 0)], [0x55000000, 0x44FFFFFF, 0x66000000], [0, .35, 1])))
    c.restore()
    for y in (-290, 235): c.drawRoundRect(skia.Rect.MakeXYWH(-125, y, 250, 60), 22, 22, tinta(0xFFD9DEE6)); c.drawRoundRect(skia.Rect.MakeXYWH(-125, y + 34, 250, 26), 13, 13, tinta(0xFF9BA4B2))
    c.drawCircle(0, -330, 52, tinta(0xFFF2F4F8)); c.drawCircle(-14, -346, 14, tinta())
    c.save(); c.rotate(7 * math.sin(t / 4))                    # o bigode
    for lado in (-1, 1):
        b = skia.Path(); b.moveTo(0, -30); b.cubicTo(70 * lado, -95, 170 * lado, -40, 215 * lado, -5); b.cubicTo(245 * lado, 20, 275 * lado, -10, 262 * lado, -48); b.cubicTo(310 * lado, 30, 235 * lado, 85, 150 * lado, 70); b.cubicTo(80 * lado, 62, 30 * lado, 45, 0, 22); b.close()
        c.drawPath(b, tinta(0xFF231815))
    c.restore()


def petshop(c, t):
    abano = 12 * math.sin(t / 2.6)
    c.save(); c.rotate(5 * math.sin(t / 5.2))
    for lado in (-1, 1):
        c.save(); c.translate(190 * lado, -170); c.rotate((-18 + abano) * lado); c.drawOval(skia.Rect.MakeXYWH(-75, -40, 150, 330), tinta(0xFF7A4522)); c.restore()
    c.drawOval(skia.Rect.MakeXYWH(-235, -260, 470, 500), tinta(0xFFC98445))
    c.drawOval(skia.Rect.MakeXYWH(20, -190, 180, 210), tinta(0xFF9A5A2B))
    c.drawOval(skia.Rect.MakeXYWH(-65, 85, 130, 190 + abano), tinta(0xFFF2738C)); c.drawLine(0, 150, 0, 225 + abano, tinta(0xFFD9516F, StrokeWidth=7))
    c.drawOval(skia.Rect.MakeXYWH(-150, -25, 300, 200), tinta(0xFFFFF1DC))
    for x in (-95, 100):
        c.drawCircle(x, -85, 40, tinta(0xFF1E1512)); c.drawCircle(x + 12, -99, 13, tinta())
    c.drawOval(skia.Rect.MakeXYWH(-62, -50, 124, 86), tinta(0xFF1E1512)); c.drawOval(skia.Rect.MakeXYWH(-34, -40, 40, 20), tinta(0xFFFFFFFF, .5))
    risco = skia.Path(); risco.moveTo(-80, 95); risco.quadTo(-40, 135, 0, 95); risco.quadTo(40, 135, 80, 95); risco.moveTo(0, 36); risco.lineTo(0, 95)
    c.drawPath(risco, tinta(0xFF1E1512, Style=skia.Paint.kStroke_Style, StrokeWidth=10, StrokeCap=skia.Paint.kRound_Cap)); c.restore()


def cafe(c, t):
    for k in (-1, 0, 1):
        v = skia.Path(); v.moveTo(k * 85, -130)
        for n in range(1, 25): v.lineTo(k * 85 + 24 * math.sin(n / 3.2 + t / 3 + k), -130 - n * 9)
        c.drawPath(v, tinta(0xFFFFFFFF, .75, Style=skia.Paint.kStroke_Style, StrokeWidth=20, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join))
    c.drawOval(skia.Rect.MakeXYWH(-290, 205, 580, 90), tinta(0xFFE8DCCB)); c.drawOval(skia.Rect.MakeXYWH(-200, 212, 400, 50), tinta(0xFFCBB99F))
    c.drawOval(skia.Rect.MakeXYWH(150, -50, 160, 180), tinta(0xFFFFFBF4, Style=skia.Paint.kStroke_Style, StrokeWidth=36))
    x = skia.Path(); x.moveTo(-220, -80); x.cubicTo(-215, 120, -150, 240, -60, 240); x.lineTo(60, 240); x.cubicTo(150, 240, 215, 120, 220, -80); x.close()
    c.drawPath(x, tinta(0xFFFFFBF4))
    c.drawOval(skia.Rect.MakeXYWH(-220, -130, 440, 100), tinta(0xFFF0E6D6)); c.drawOval(skia.Rect.MakeXYWH(-196, -118, 392, 78), tinta(0xFF5B3219)); c.drawOval(skia.Rect.MakeXYWH(-120, -100, 200, 40), tinta(0xFFC58A54))
    for k in (-60, 60): c.drawCircle(k, 60, 15, tinta(0xFF5B3219))
    c.drawArc(skia.Rect.MakeXYWH(-45, 55, 90, 70), 20, 140, False, tinta(0xFF5B3219, Style=skia.Paint.kStroke_Style, StrokeWidth=11, StrokeCap=skia.Paint.kRound_Cap))


# nome, desenho, fundo, cor da tela, botão do site
NEGOCIOS = (('PIZZARIA?', pizza, 0xFFD8321F, 0xFFFFE9C7, 'Montar minha pizza'), ('BARBEARIA?', barbearia, 0xFF17407F, 0xFFDCE8F8, 'Marcar horário'),
            ('PET SHOP?', petshop, 0xFFFFA91F, 0xFFFFF3D6, 'Agendar banho'), ('CAFÉ?', cafe, 0xFF1F6B4C, 0xFFDDF0E4, 'Ver cardápio'))


@lru_cache(None)
def tela_negocio(k):
    """Um site de mentira, só para a ideia: barra, desenho no meio e o botão que importa para aquele negócio."""
    _, _, fundo, claro, botao = NEGOCIOS[k]
    s = skia.Surface(640, 1333); c = s.getCanvas(); c.clear(claro)
    c.drawRoundRect(skia.Rect.MakeXYWH(48, 78, 210, 34), 17, 17, tinta(fundo))
    for y in (74, 96, 118): c.drawRoundRect(skia.Rect.MakeXYWH(530, y, 62, 9), 4, 4, tinta(fundo))
    c.drawCircle(320, 610, 300, tinta(fundo, .16))
    for y, w in ((985, 430), (1030, 300)): c.drawRoundRect(skia.Rect.MakeXYWH(320 - w / 2, y, w, 22), 11, 11, tinta(fundo, .4))
    c.drawRoundRect(skia.Rect.MakeXYWH(70, 1110, 500, 124), 62, 62, tinta(fundo))
    f = fonte('Fredoka', 50); c.drawString(botao, 320 - f.measureText(botao) / 2, 1189, f, tinta())
    return s.makeImageSnapshot()


def cena_negocios(c, f):
    """16-18 s: um negócio por batida, para quem assiste se reconhecer."""
    k, t = divmod(f - 960, 30)
    nome, desenho, fundo, _, _ = NEGOCIOS[k]
    c.clear(fundo); degrade(c, 540, 1150, 1000, 0xFFFFFF, .28)
    m = mola(0, t + 2, 20); lado = k % 2 * 2 - 1
    celular(c, tela_negocio(k), plano(540, 1270, .84 * mix(.86, 1, m), ry=lado * mix(40, 9 - t * .25, m), rz=-lado * 3))
    c.save(); c.translate(540, 1222); e = 1.12 * m; c.scale(e, e); c.rotate(-lado * (1 - m) * 40)
    c.saveLayer(None, skia.Paint(ImageFilter=skia.ImageFilters.DropShadow(0, 26, 20, 20, 0x66000000))); desenho(c, t); c.restore(); c.restore()
    f_ = fonte('Syne', 74); c.drawString('E O SEU?', 540 - f_.measureText('E O SEU?') / 2, 322, f_, tinta(0xFFFFFFFF, .92))
    bloco(c, [nome], 372, t + 3, (0xFFFFFFFF,), pulo=.35)
    if t < 3: c.drawColor(skia.Color(255, 255, 255, 150 - 50 * t))


def cena_fim(c, f):
    """18-20 s: a pergunta e o link, com os negócios girando em volta."""
    fundo_noite(c, f)
    i = f - 1080
    m = mola(0, i + 2, 30)
    for frente in (0, 1):
        for k, (_, desenho, _, _, _) in enumerate(NEGOCIOS):
            a = k * math.pi / 2 + i / 38 + .5
            if (math.sin(a) > 0) == bool(frente):
                e = (.3 + .09 * math.sin(a)) * m
                c.save(); c.translate(540 + 385 * m * math.cos(a), 1700 + 90 * math.sin(a)); c.scale(e, e); desenho(c, i + 20); c.restore()
        if not frente:
            s = skia.Surface(640, 1333); q = s.getCanvas(); q.clear(NOITE)
            for n, cor in enumerate((0x8A3FFC, 0xFF7A1A, 0x7ED321, 0xFF2D3F)):
                a = i / 12 + n * math.pi / 2; q.drawCircle(320 + 170 * math.cos(a), 560 + 230 * math.sin(a), 330, tinta(0xFF000000 | cor, .5, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 110)))
            g = fonte('Syne', 640); q.drawString('?', 320 - g.measureText('?') / 2, 800, g, tinta())
            celular(c, s.makeImageSnapshot(), plano(540, 1640, .62 * m, ry=10 * math.sin(i / 20)), brilho=.14)
    bloco(c, ['E O SEU,', 'VAI SER', 'O QUÊ?'], 236, i + 1, (0xFFFFFFFF, 0xFFFFFFFF, 0xFFFF7A1A), passo=5)
    b = mola(26, i, 24)
    if b > 0:
        F = fonte('Geist', 64); url = 'nucleo-estudio-beta'; w = F.measureText(url) + 96
        c.save(); c.translate(540, 960); c.scale(b, b)
        c.drawRoundRect(skia.Rect.MakeXYWH(-w / 2, -60, w, 120), 60, 60, tinta(0xFFFFFFFF)); c.drawString(url, -w / 2 + 48, 21, F, tinta(NOITE)); c.restore()
    texto(c, ['cada imagem deste vídeo é 100% código'], fonte('Geist', 36), 540, 1078, i - 38, 0xFFD9D6E6, passo=2)
    # crédito exigido pela licença da música
    texto(c, ['Música: "Fork and Spoon", Kevin MacLeod (incompetech.com), CC BY 4.0'], fonte('Geist', 24), 540, 1136, i - 44, 0xFFA5A1B8, passo=1)


def desenha(f):
    s = skia.Surface(L, A); c = s.getCanvas()
    for ate, cena in ((150, cena_caderno), (330, cena_dany), (540, cena_easy), (855, cena_nucleo), (960, cena_tres), (1080, cena_negocios), (TOTAL, cena_fim)):
        if f < ate: cena(c, f); return s


# ---------- saída ----------
def trecho(a, b, saida):
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{L}x{A}', '-r', str(FPS), '-i', '-',
                           '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-threads', '2',
                           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', saida], stdin=subprocess.PIPE)
    for f in range(a, b): ff.stdin.write(desenha(f).toarray(colorType=skia.kRGBA_8888_ColorType).tobytes())
    ff.stdin.close()
    if ff.wait(): raise SystemExit(f'ffmpeg falhou em {saida}')


def main():
    cortes = [0, 310, 600, 900, TOTAL]
    partes = [Q / f'parte{k}.mp4' for k in range(4)]
    ps = [Process(target=trecho, args=(cortes[k], cortes[k + 1], str(partes[k]))) for k in range(4)]
    for p in ps: p.start()
    trilha.faz(Q / 'trilha.wav')
    for p in ps: p.join()
    assert all(p.exitcode == 0 for p in ps), 'um dos trechos falhou'
    (Q / 'partes.txt').write_text(''.join(f"file '{p.name}'\n" for p in partes))
    saida = AQUI / 'comercial.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-i', str(Q / 'partes.txt'), '-i', str(Q / 'trilha.wav'),
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', str(saida)], check=True)
    n = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-count_packets', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(saida)], text=True)
    assert int(n.strip(', \n')) == TOTAL, f'esperava {TOTAL} quadros, saiu {n}'
    print(saida, 'ok')


if __name__ == '__main__':
    if sys.argv[1:]:
        for n in map(int, sys.argv[1:]): desenha(n).makeImageSnapshot().save(str(Q / f'teste_{n}.jpg'), skia.kJPEG)
    else: main()
