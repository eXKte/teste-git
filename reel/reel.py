"""Reel narrado sobre o comercial: 1440x2560 a 60 fps, desenhado em Python (Skia) com as ferramentas de ../comercial.

  python reel.py "<modelo>"            gera reel.mp4 e capa.jpg; <modelo> é o nome que aparece na tela
  python reel.py "<modelo>" 90 560 ... gera só esses quadros em quadros/teste_N.jpg
Antes: python narracao.py "<modelo>" (voz e tempo de cada palavra) e ../comercial/comercial.mp4 pronto.
"""
import json
import math
import re
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Process
from pathlib import Path

import numpy as np
import skia

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parent / 'comercial'))
import comercial as k                                                    # noqa: E402
from comercial import L, A, SUAVE, celular, fonte, mix, mola, plano, sai, sst, tinta  # noqa: E402

Q, E, FPS = AQUI / 'quadros', 4 / 3, 60                                  # E: 1080 -> 1440 de largura
PAPEL, INK, BRASA, CINZA = 0xFFF4EFE6, 0xFF1B1815, 0xFFE8502B, 0xFFB9B0A2
PEDIDO = 'Cria um vídeo comercial de 20 segundos com gancho apresentando os sites que fizemos, 100% em código, nem um único arquivo em HTML'
MODELO = sys.argv[1] if len(sys.argv) > 1 else ''
V = json.loads((Q / 'voz.json').read_text())                             # [{ini, fim, palavras: [[texto, ini, fim]]}], em segundos do vídeo
FIM = V[-1]['fim_video']
TOTAL = round(FIM * FPS)


def p(n, trecho, fim=False):
    """Quadro em que a narração n diz `trecho`."""
    for w, a, b in V[n]['palavras']:
        if trecho in w.lower(): return round((b if fim else a) * FPS)
    raise KeyError(trecho)


INI = [round(v['corte'] * FPS) for v in V] + [TOTAL]                     # corte de cena de cada fala
RES = round(V[6]['corte'] * FPS) - 510                                   # o trecho do comercial ocupa 8,5 s antes da fala 6


MUSICA = math.ceil(p(4, 'colocou') / 30) * 30                          # a música volta na primeira batida depois de "colocou"


# ---------- ferramentas ----------
@lru_cache(4)
def video(nome): return sorted((Q / nome).glob('*.jpg'))


@lru_cache(6)
def foto(nome, i): v = video(nome); return skia.Image.open(str(v[max(0, min(len(v) - 1, int(i)))])).makeRasterImage()


@lru_cache(None)
def mascara(arquivo):
    """O próprio código-fonte como máscara: 90 colunas x 88 linhas, em branco."""
    s = skia.Surface(int(L * E), int(A * E)); c = s.getCanvas(); c.scale(E, E); f = fonte('Mono', 20)
    linhas = [x for x in Path(arquivo).read_text().splitlines() if x.strip()]; col = 0
    corrido = ' '.join(re.sub(r'\s+', ' ', x.strip()) for x in linhas)
    for j in range(90): c.drawString(corrido[col:col + 91], -4, 18 + j * 22, f, tinta()); col += 91
    return s.makeImageSnapshot()


def em_codigo(c, img, arquivo, topo=0.0, base=1.0):
    """Troca a faixa [topo, base] da tela pela imagem escrita em código: cada letra tem a cor do ponto que ela cobre."""
    if base <= topo: return
    pix = skia.Surface(90, 88); pix.getCanvas().drawImageRect(img, skia.Rect(90, 88), SUAVE)
    c.save(); c.clipRect(skia.Rect.MakeLTRB(0, topo * A, L, base * A)); c.drawColor(0xFF0C0A09)
    c.saveLayer()
    ganho = skia.ColorFilters.Matrix([1.5, 0, 0, 0, .13, 0, 1.5, 0, 0, .12, 0, 0, 1.5, 0, .12, 0, 0, 0, 1, 0])
    c.drawImageRect(pix.makeImageSnapshot(), skia.Rect(L, A), skia.SamplingOptions(skia.FilterMode.kNearest), skia.Paint(ColorFilter=ganho))
    c.drawImageRect(mascara(arquivo), skia.Rect(L, A), SUAVE, skia.Paint(BlendMode=skia.BlendMode.kDstIn)); c.restore(); c.restore()
    if 0 < base < 1:                                                     # a linha que varre a tela
        c.drawRect(skia.Rect.MakeXYWH(0, base * A - 60, L, 60), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, base * A - 60), (0, base * A)], [0x00E8502B, 0x99E8502B])))
        c.drawRect(skia.Rect.MakeXYWH(0, base * A - 4, L, 8), tinta(0xFFFFE3D6))


def papel(c):
    c.clear(PAPEL)
    for y in range(24, A, 48):
        for x in range(24, L, 48): c.drawCircle(x, y, 1.7, tinta(0xFFD9D0C1))
    # a parte de baixo fica sob os botões do Instagram: só textura, o código do comercial em relevo
    c.save(); c.clipRect(skia.Rect.MakeXYWH(0, 1330, L, 590)); c.saveLayer()
    c.drawImageRect(mascara(k.AQUI / 'comercial.py'), skia.Rect(L, A), SUAVE, skia.Paint(ColorFilter=skia.ColorFilters.Blend(0xFFCFC4B2, skia.BlendMode.kSrcIn)))
    c.drawRect(skia.Rect.MakeXYWH(0, 1330, L, 590), skia.Paint(BlendMode=skia.BlendMode.kDstIn, Shader=skia.GradientShader.MakeLinear([(0, 1330), (0, 1700)], [0x00000000, 0xFF000000])))
    c.restore(); c.restore()


def cartao(c, x, y, w, h, r=44, cor=0xFFFFFFFF, sombra=.16):
    ret = skia.Rect.MakeXYWH(x, y, w, h)
    c.drawRoundRect(ret.makeOffset(0, 22), r, r, tinta(0xFF3A2A18, sombra, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 30)))
    c.drawRoundRect(ret, r, r, tinta(cor))


def quebra(txt, f, larg):
    linhas = ['']
    for w in txt.split(' '):
        t = (linhas[-1] + ' ' + w).strip()
        if f.measureText(t) > larg and linhas[-1]: linhas.append(w)
        else: linhas[-1] = t
    return linhas


def comercial_cheio(c, f):
    c.save()
    for ate, cena in ((150, k.cena_caderno), (330, k.cena_dany), (540, k.cena_easy), (855, k.cena_nucleo), (960, k.cena_tres), (1080, k.cena_negocios), (1200, k.cena_fim)):
        if f < ate: cena(c, f); break
    c.restore()


@lru_cache(None)
def onda():
    """Volume da narração, um valor por quadro."""
    return np.load(Q / 'onda.npy')


# ---------- legenda ----------
def paginas(n):
    """Junta as palavras da fala n em telas de até 3 palavras, sem atravessar fim de frase."""
    tela, larg = [], 0
    for w in V[n]['palavras']:
        if tela and (len(tela) == 3 or larg + len(w[0]) > 17): yield tela; tela, larg = [], 0
        tela.append(w); larg += len(w[0]) + 1
        if w[0][-1] in '.?!:': yield tela; tela, larg = [], 0
    if tela: yield tela


def legenda(c, f, n, y=1236, clara=False):
    """Uma tela por vez; a etiqueta corre de palavra em palavra junto com a voz, e algumas palavras fazem o que dizem."""
    t = f / FPS; tela = None
    todas = list(paginas(n))
    for j, q in enumerate(todas):
        prox = todas[j + 1][0][1] if j + 1 < len(todas) else q[-1][2] + .35
        if q[0][1] - .07 <= t < prox - .07: tela = q
    if not tela: return
    ft = fonte('GeistForte', 92); vao = 44
    larg = [ft.measureText(w[0]) for w in tela]; tot = sum(larg) + vao * (len(tela) - 1)
    e = min(1, 900 / tot); x0 = -tot / 2; xs = [x0 + sum(larg[:j]) + vao * j for j in range(len(tela))]
    at = max([j for j, w in enumerate(tela) if t >= w[1] - .05] or [0]); q = f - (tela[at][1] - .05) * FPS
    ent = mola(0, f - (tela[0][1] - .07) * FPS + 3, 16)
    c.save(); c.translate(L / 2, y); c.scale(e * mix(.82, 1, ent), e * mix(.82, 1, ent))
    if clara: c.drawRoundRect(skia.Rect.MakeXYWH(-tot / 2 - 48, -108, tot + 96, 166), 44, 44, tinta(0xFF0C0A09, .9))
    # etiqueta: sai da palavra anterior e chega na atual
    v = sai(0, 7, q) if at else 1
    px, pw = (mix(xs[at - 1], xs[at], v), mix(larg[at - 1], larg[at], v)) if at else (xs[0], larg[0])
    c.drawRoundRect(skia.Rect.MakeXYWH(px - 20, -84, pw + 40, 118), 26, 26, tinta(BRASA))
    for j, (w, a, b) in enumerate(tela):
        cor = 0xFFFFFFFF if j == at or clara else INK
        alfa = 1 if j <= at else .34
        x, chave = xs[j], re.sub(r'\W', '', w.lower())
        if chave == 'cortado' and j == at:                               # sai cortada ao meio
            d = 16 * sai(2, 12, q)
            for cima in (1, 0):
                c.save(); c.clipRect(skia.Rect.MakeXYWH(x - 60, -140 if cima else -26, larg[j] + 120, 114)); c.drawString(w, x + (d if cima else -d), 0, ft, tinta(cor)); c.restore()
        elif chave in ('música', 'conversar') and j == at:               # as letras dançam
            for m, ch in enumerate(w): c.drawString(ch, x + ft.measureText(w[:m]), -15 * math.sin(q / 4 - m * .9) * sst(0, 6, q), ft, tinta(cor))
        elif chave == 'voz' and j == at:                                 # pulsa com o volume da própria voz
            s = 1 + .28 * onda()[min(f, len(onda()) - 1)]
            c.save(); c.translate(x + larg[j] / 2, -30); c.scale(s, s); c.drawString(w, -larg[j] / 2, 30, ft, tinta(cor)); c.restore()
        else:
            s = 1 + .09 * math.exp(-max(0, q) / 5) if j == at else 1
            c.save(); c.translate(x + larg[j] / 2, -30); c.scale(s, s); c.drawString(w, -larg[j] / 2, 30, ft, tinta(cor, alfa)); c.restore()
    c.restore()


# ---------- cenas ----------
def titulo(c, linhas, base, f, t0s, cor=0xFFFFFFFF, larg=900):
    """Título em bloco ancorado pela linha de baixo; cada linha dá um salto quando é dita."""
    ft = fonte('Syne', 100); y = base
    for txt, t0 in reversed(list(zip(linhas, t0s))):
        e = larg / ft.measureText(txt); alt = 71 * e; s = 1 + .07 * math.exp(-max(0, f - t0) / 5) * (f >= t0)
        c.save(); c.translate(L / 2, y - alt / 2); c.scale(e * s, e * s)
        c.drawString(txt, -larg / e / 2, 35.5, ft, tinta(0xFF000000, .55, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 9)))
        c.drawString(txt, -larg / e / 2, 35.5, ft, tinta(BRASA if f >= t0 and txt == linhas[-1] else cor)); c.restore()
        y -= alt + (62 if any(x in txt for x in 'ÃÉÍÊ') else 34)


def cena_gancho(c, f):
    """O buraco negro explode no primeiro instante; em "escrito" a imagem vira código."""
    img = k.quadro('mergulho', 188 + 2 * f if f < 17 else min(345, 205 + f))
    treme = 22 * math.exp(-abs(f - 18) / 7) if f >= 16 else 0
    c.save(); c.translate(treme * math.sin(f * 2.1), treme * math.cos(f * 2.7)); c.translate(540, 960); s = 1.03 + .0006 * f; c.scale(s, s); c.translate(-540, -960)
    c.drawImageRect(img, skia.Rect(L, A), SUAVE); c.restore()
    vira = p(0, 'escrito') - 14; q = f - vira
    if q > 0:
        d = sai(0, 26, q); em_codigo(c, img, k.AQUI / 'comercial.py', 0, d)
    # daqui para baixo o site mostra o texto dele: escurece para não brigar com o título
    c.drawRect(skia.Rect.MakeXYWH(0, 1000, L, 920), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 1000), (0, 1180)], [0x00060814, skia.Color(6, 8, 20, int(255 * sst(50, 80, f)))]))) if q <= 0 else None
    c.drawRect(skia.Rect.MakeXYWH(0, 640, L, 640), skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, 640), (0, 1280)], [0x00000000, 0xCC06050A, 0x00000000], [0, .55, 1])))
    if q < 6: titulo(c, ['ESSE VÍDEO', 'NÃO FOI', 'EDITADO.'], 1170, f, [p(0, 'esse'), p(0, 'não'), p(0, 'editado')])
    else:
        txt = 'FOI ESCRITO.'[:max(0, int((q - 6) / 1.7))]; ft = fonte('Mono', 122); x = 540 - ft.measureText('FOI ESCRITO.') / 2
        c.drawRoundRect(skia.Rect.MakeXYWH(x - 34, 930, ft.measureText('FOI ESCRITO.') + 68, 186), 30, 30, tinta(0xFF0C0A09, .93))
        c.drawString(txt, x, 1066, ft, tinta())
        if q // 14 % 2 == 0 or len(txt) < 12: c.drawRect(skia.Rect.MakeXYWH(x + ft.measureText(txt) + 6, 966, 14, 116), tinta(BRASA))


def composer(c, y, h, txt, cursor, envia=0.0, marca=(), tam=66):
    """Caixa de mensagem: texto, cursor e botão de enviar."""
    cartao(c, 70, y, 940, h, 56)
    ft = fonte('Geist', tam); linhas = quebra(PEDIDO if txt and PEDIDO.startswith(txt) else txt, ft, 830); resta = len(txt); yy = y + 46 + tam; cx, cy = 126, yy
    for l in linhas:
        parte = l[:max(0, resta)]; resta -= len(l) + 1
        for m in marca:
            if m in l and len(parte) >= l.index(m) + len(m):
                a = 126 + ft.measureText(l[:l.index(m)]); c.drawRoundRect(skia.Rect.MakeXYWH(a - 8, yy - 58, ft.measureText(m) + 16, 78), 14, 14, tinta(0xFFFFD2BF))
        c.drawString(parte, 126, yy, ft, tinta(INK))
        if parte: cx, cy = 126 + ft.measureText(parte), yy
        yy += tam * 1.27
    if cursor: c.drawRoundRect(skia.Rect.MakeXYWH(cx + 6, cy - tam * .85, 8, tam * 1.09), 4, 4, tinta(BRASA))
    s = 1 - .16 * math.sin(math.pi * envia) if envia < 1 else 1
    c.save(); c.translate(938, y + h - 74); c.scale(s, s); c.drawCircle(0, 0, 46, tinta(BRASA))
    seta = skia.Path(); seta.moveTo(0, 20); seta.lineTo(0, -20); seta.moveTo(-17, -3); seta.lineTo(0, -21); seta.lineTo(17, -3)
    c.drawPath(seta, tinta(0xFFFFFFFF, Style=skia.Paint.kStroke_Style, StrokeWidth=9, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)); c.restore()


def selo(c, y, m=1.0):
    ft = fonte('GeistForte', 50); w = ft.measureText(MODELO) + 118
    c.save(); c.translate(540, y); c.scale(m, m); c.drawRoundRect(skia.Rect.MakeXYWH(-w / 2, -46, w, 92), 46, 46, tinta(INK))
    c.drawCircle(-w / 2 + 48, 0, 13, tinta(BRASA)); c.drawString(MODELO, -w / 2 + 80, 17, ft, tinta(PAPEL)); c.restore()


def cena_pedido(c, f):
    papel(c); i = f - INI[1]; dur = INI[2] - INI[1]
    m = mola(-4, i, 26); n = int(len(PEDIDO) * min(1, max(0, (i - 10) / (dur - 34))))
    c.save(); c.concat(plano(540, 760 + (1 - m) * 700, 1, rx=(1 - m) * 30, eixo=(540, 760)))
    composer(c, 430, 640, PEDIDO[:n], n < len(PEDIDO) or i // 14 % 2 == 0, max(0, min(1, (i - dur + 14) / 12)), ('20 segundos', '100% em código,'))
    c.restore()
    selo(c, 338, mola(max(4, p(1, 'claude') - INI[1] - 4), i, 20))
    legenda(c, f, 1)


def cena_quinze(c, f):
    """O relógio corre até 15 min e o comercial da primeira resposta aparece."""
    papel(c); i = f - INI[2]; chega = p(2, 'comercial') - INI[2] - 8
    v = sst(2, chega - 14, i); some = sst(chega - 6, chega + 6, i); ft = fonte('GeistForte', 330)
    if some < 1:
        seg = int(v * 900); txt = f'{seg // 60:02d}:{seg % 60:02d}'
        c.save(); c.translate(540, 700 - 300 * some); s = (1 + .1 * math.exp(-max(0, i - chega + 14) / 5) * (v >= 1)) * (1 - .5 * some); c.scale(s, s)
        lar = 5 * 190
        for j, ch in enumerate(txt): c.drawString(ch, -lar / 2 + j * 190 + 95 - ft.measureText(ch) / 2, 90, ft, tinta(BRASA if v >= 1 else INK, 1 - some))
        c.restore()
        c.save(); c.translate(540, 900); c.drawRoundRect(skia.Rect.MakeXYWH(-400, -10, 800, 20), 10, 10, tinta(0xFFE0D7C8, 1 - some)); c.drawRoundRect(skia.Rect.MakeXYWH(-400, -10, 800 * v, 20), 10, 10, tinta(BRASA, 1 - some)); c.restore()
    m = mola(chega, i, 30)
    if m > 0:
        celular(c, foto('v1', 30 + max(0, i - chega)), plano(540, mix(1900, 690, m), .56, ry=16 * (1 - m) + 7 * math.sin(i / 22), rz=-3), brilho=.1)
        etq(c, 'primeira resposta', 540, 330, i - chega - 8)
    legenda(c, f, 2)


def etq(c, txt, x, y, t, gira=-2.5, cor=INK):
    m = mola(0, t, 20)
    if m <= 0: return
    ft = fonte('GeistForte', 54); w = ft.measureText(txt) + 72
    c.save(); c.translate(x, y); c.rotate(gira); c.scale(max(.01, m), mix(.7, 1, m)); c.drawRoundRect(skia.Rect.MakeXYWH(-w / 2, -48, w, 96), 24, 24, tinta(cor)); c.drawString(txt, -w / 2 + 36, 19, ft, tinta(PAPEL)); c.restore()


def risco(c, t):
    v = sai(0, 12, t)
    if v > 0: c.drawLine(-190, 150, -190 + 380 * v, 150 - 300 * v, tinta(BRASA, StrokeWidth=30, StrokeCap=skia.Paint.kRound_Cap))


def icone_camera(c):
    c.drawRoundRect(skia.Rect.MakeXYWH(-170, -90, 230, 190), 34, 34, tinta(INK)); q = skia.Path(); q.addPoly([skia.Point(78, 0), skia.Point(170, -70), skia.Point(170, 80)], True)
    c.drawPath(q, tinta(INK)); c.drawPath(q, tinta(INK, Style=skia.Paint.kStroke_Style, StrokeWidth=20, StrokeJoin=skia.Paint.kRound_Join)); c.drawCircle(-55, 5, 52, tinta(PAPEL)); c.drawCircle(-55, 5, 26, tinta(INK))


def icone_editor(c):
    for y, partes in ((-95, ((-170, 130, INK), (-28, 190, CINZA))), (-20, ((-170, 210, CINZA), (52, 118, INK))), (55, ((-130, 90, INK), (-28, 150, CINZA)))):
        for x, w, cor in partes: c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, 58), 14, 14, tinta(cor))
    c.drawRect(skia.Rect.MakeXYWH(6, -130, 8, 270), tinta(INK)); c.drawCircle(10, -134, 20, tinta(INK))


class Passo:
    """Canvas que só deixa passar os primeiros n desenhos: mostra a pizza sendo montada comando a comando."""
    def __init__(s, c, n): s.c, s.n = c, n
    def __getattr__(s, nome):
        g = getattr(s.c, nome)
        if not nome.startswith('draw'): return g
        def d(*a, **q):
            s.n -= 1
            return g(*a, **q) if s.n >= 0 else None
        return d


@lru_cache(None)
def codigo_pizza():
    s = (k.AQUI / 'comercial.py').read_text(); a = s.index('def pizza('); return [x for x in s[a:s.index('def barbearia')].splitlines() if x.strip()]


@lru_cache(None)
def parede():
    """Os 1.200 quadros do comercial lado a lado."""
    s = skia.Surface(40 * 108, 30 * 192); c = s.getCanvas()
    for j, a in enumerate(video('mini')): c.drawImage(skia.Image.open(str(a)), j % 40 * 108, j // 40 * 192)
    return s.makeImageSnapshot().withDefaultMipmaps()


def cena_codigo(c, f):
    papel(c); i = f - INI[3]
    ed, cod, mil = (p(3, w) - INI[3] - 5 for w in ('programa', 'cada', 'mil'))
    for t0, fim, ic in ((-3, ed - 2, icone_camera), (ed - 3, cod - 2, icone_editor)):
        m = mola(t0, i, 22) * (1 - sst(fim - 5, fim + 2, i))
        if m > 0:
            c.save(); c.translate(540, 700); c.scale(1.75 * m, 1.75 * m); ic(c); risco(c, i - t0 - 14); c.restore()
    if cod - 2 < i < mil + 12:
        q = i - cod; m = mola(-2, q, 24); n = q * 1.35; s = 1 - sst(mil - cod - 2, mil - cod + 12, q)
        c.save(); c.translate(540, 560); c.scale(.92 * m * s, .92 * m * s); c.rotate(-q * .5); k.pizza(Passo(c, n), max(0, q - 34)); c.restore()
        c.save(); c.translate((1 - m) * 900, 0); c.saveLayerAlpha(None, int(255 * s)); cartao(c, 50, 850, 980, 240, 34, 0xFF16130F, .3); c.clipRect(skia.Rect.MakeXYWH(50, 862, 980, 216))
        linhas = codigo_pizza(); at = min(len(linhas) - 1, n / 5); ft = fonte('Mono', 31)
        for j, l in enumerate(linhas):
            y = 985 + (j - at) * 46
            if 840 < y < 1120:
                perto = abs(j - at) < .6
                if perto: c.drawRect(skia.Rect.MakeXYWH(50, y - 33, 980, 46), tinta(BRASA, .28))
                c.drawString(l[4:], 84, y, ft, tinta(0xFFFFFFFF if perto else 0xFF9A8F80))
        c.restore(); c.restore()
    if i > mil - 4:
        q = i - mil + 4; z = sai(0, 44, q); im = parede(); lx, ly = 25 * 108 + 54, 24 * 192 + 96     # começa num quadro só e recua até caber tudo
        c.save(); c.concat(plano(540, mix(620, 700, z), mix(4.6, .33, z), rx=22 * z, ry=-14 * z, rz=5 * z + q * .02, eixo=(mix(lx, 2160, z), mix(ly, 2880, z)), d=mix(9000, 2600, z)))
        c.drawImage(im, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), tinta(0xFFFFFFFF, sst(0, 8, q))); c.restore()
        ft = fonte('Syne', 210); num = f'{int(1200 * sai(4, 40, q)):,}'.replace(',', '.'); w = ft.measureText(num)
        c.drawRoundRect(skia.Rect.MakeXYWH(540 - w / 2 - 50, 540, w + 100, 290), 50, 50, tinta(INK, sst(2, 10, q))); c.drawString(num, 540 - w / 2, 722, ft, tinta(0xFFFFFFFF, sst(2, 10, q)))
        ft = fonte('GeistForte', 52); c.drawString('quadros', 540 - ft.measureText('quadros') / 2, 794, ft, tinta(0xFFFFB59E, sst(6, 14, q)))
    legenda(c, f, 3, clara=i > mil - 14)


def balao(c, txt, y, t, some=0.0):
    m = mola(0, t, 22) * (1 - some)
    if m <= 0: return
    ft = fonte('Geist', 64); linhas = quebra(txt, ft, 780); w = max(map(ft.measureText, linhas)) + 92; h = 76 * len(linhas) + 58
    c.save(); c.translate(1010, y + h); c.scale(m, m); c.drawRoundRect(skia.Rect.MakeXYWH(-w, -h, w, h), 48, 48, tinta(INK)); c.drawRect(skia.Rect.MakeXYWH(-46, -46, 46, 46), tinta(INK))
    for j, l in enumerate(linhas): c.drawString(l, -w + 46, -h + 88 + j * 76, ft, tinta(PAPEL))
    c.restore()


def cena_conversa(c, f):
    papel(c); i = f - INI[4]
    pc, ok, mus, poe = (p(4, w) - INI[4] for w in ('computador', 'consertou', 'faltou', 'colocou')); poe = MUSICA - INI[4]
    troca = sst(mus - 10, mus + 2, i)
    balao(c, 'Na parte do Pc, ele ficou um pouco cortado.', 290, i - 4, troca)
    balao(c, 'Quero uma trilha sonora', 330, i - mus - 2)
    ent = mola(6, i, 30); m = plano(540 + 8 * math.sin(i / 25), mix(1900, 838, ent), .47, ry=9 * math.sin(i / 24), rz=2)
    if troca < 1: antes, depois = foto('v1', min(575, 470 + i * .5)), foto('v5', min(534, 474 + max(0, i - ok) * .8))
    else: antes = depois = foto('v5', 60 + (i - mus) * .9)
    v = sst(ok - 8, ok + 12, i)
    s = skia.Surface(1080, 1920); q = s.getCanvas(); q.drawImage(antes, 0, 0)
    if v > 0 and troca < 1:
        q.save(); q.clipRect(skia.Rect.MakeXYWH(0, 0, 1080, 1920 * v)); q.drawImage(depois, 0, 0); q.restore()
        if v < 1: q.drawRect(skia.Rect.MakeXYWH(0, 1920 * v - 8, 1080, 16), tinta(BRASA))
    celular(c, s.makeImageSnapshot(), m, brilho=.08)
    if v >= 1 and troca < 1: etq(c, 'inteiro', 800, 1040, i - ok - 12, 4, BRASA)
    if i > mus:                                                          # barras de som saem dos lados do celular quando a música entra
        g = sst(poe - 4, poe + 10, i); mudo = 1 - g
        for lado in (-1, 1):
            for j in range(9):
                h = 14 + g * (60 + 210 * abs(math.sin(i / 7.5 * math.pi / 2 + j * 1.3)) * (1 - j / 12)); x = 540 + lado * (215 + j * 36)
                c.drawRoundRect(skia.Rect.MakeXYWH(x - 10, 838 - h / 2, 20, h), 10, 10, tinta(BRASA if g > .1 else CINZA, .5 * mudo + g))
    legenda(c, f, 4)


# comercial em tela cheia: (quadro do trecho em que começa, quadro do comercial)
CORTES = ((0, 58), (60, 236), (120, 480), (180, 592), (210, 780))


def cena_resultado(c, f):
    q = f - RES; ini, de = [x for x in CORTES if x[0] <= q][-1]
    comercial_cheio(c, de + q - ini)


def cena_olha(c, f):
    """O celular cresce até virar a tela."""
    papel(c); i = f - INI[5]; dur = RES - INI[5]; z = sst(dur - 22, dur, i) ** 2
    s = skia.Surface(1080, 1920); s.getCanvas().drawImage(foto('v5', 58 - (dur - i) * .5), 0, 0); m = mola(0, i, 26)
    celular(c, s.makeImageSnapshot(), plano(540, mix(mix(838, 690, m), 960, z), mix(mix(.47, .58, m), 1.6875, z), ry=(1 - z) * 10 * math.sin(i / 16), rz=-3 * (1 - z)), corte=1 - z)
    if z < .5: legenda(c, f, 5)


def cena_boneca(c, f):
    """A tela vira um celular que passa este mesmo vídeo, acelerado; depois tudo vira o código deste arquivo."""
    c.clear(0xFF14110E); k.degrade(c, 540, 700, 1000, 0xE8502B, .34); i = f - INI[6]
    vira, voz = p(6, 'código') - INI[6] - 10, p(6, 'voz') - INI[6]; z = sai(-2, 34, i)
    if z < .12: tela = foto('v5', 1079)
    else: tela = desenha(int(min(1, max(0, (i - 4) / (vira + 26))) * (INI[6] - 1)), .6).makeImageSnapshot()
    celular(c, tela, plano(540, mix(960, 705, z), mix(1.6875, .68, z), rz=-3 * math.sin(i / 30) * z, ry=9 * math.sin(i / 26) * z), corte=z)
    if i > vira: em_codigo(c, c.getSurface().makeImageSnapshot(), __file__, 0, sai(0, 30, i - vira))
    if i > voz - 12:                                                     # a onda é a narração de verdade, passando
        a = sst(voz - 12, voz - 2, i); o = onda(); c.drawRoundRect(skia.Rect.MakeXYWH(90, 540, 900, 330), 60, 60, tinta(0xFF0C0A09, .94 * a))
        for j in range(31):
            h = 12 + 230 * float(o[min(len(o) - 1, max(0, f - abs(j - 15) * 2))]) * (1 - abs(j - 15) / 22); c.drawRoundRect(skia.Rect.MakeXYWH(540 + (j - 15) * 27 - 8, 705 - h * a / 2, 16, h * a), 8, 8, tinta(BRASA, a))
    legenda(c, f, 6, clara=True)


IDEIAS = ('um cardápio que se mexe', 'um convite de casamento', 'um jogo do meu bairro', 'um site pra minha loja')


def cena_fim(c, f):
    papel(c); i = f - INI[7]; dur = TOTAL - INI[7]
    m = mola(-4, i, 26); ciclo = 46; q = i % ciclo; ideia = IDEIAS[i // ciclo % 4]
    ideia = ideia[:int(max(0, min(q, (ciclo - q) * 3 if i // ciclo < (dur - 24) // ciclo else q)) * .9)]      # escreve e apaga; a última fica
    c.save(); c.concat(plano(540, 700 + (1 - m) * 700, 1, rx=(1 - m) * 30, eixo=(540, 700))); composer(c, 450, 480, 'Cria ' + ideia, i // 10 % 2 == 0 or q < 30, tam=96); c.restore()
    etq(c, 'escreve nos comentários', 540, 330, i - p(7, 'pediria') + INI[7] - 6)
    legenda(c, f, 7)
    ft = fonte('Geist', 28); t = 'Música: "Fork and Spoon", Kevin MacLeod (incompetech.com), CC BY 4.0'; c.drawString(t, 540 - ft.measureText(t) / 2, 1326, ft, tinta(0xFF7D7365, sst(6, 16, i)))
    v = sst(dur - 20, dur, i) ** 2                                       # o botão cresce, vira o buraco negro e o vídeo recomeça
    if v > 0:
        c.save(); c.clipPath(skia.Path.Circle(mix(938, 540, v), mix(856, 700, v), 46 + 1500 * v), doAntiAlias=True); c.drawImageRect(k.quadro('mergulho', 188 - (dur - i) // 2), skia.Rect(L, A), SUAVE); c.restore()


CENAS = (cena_gancho, cena_pedido, cena_quinze, cena_codigo, cena_conversa, cena_olha, cena_boneca, cena_fim)


def desenha(f, e=E):
    s = skia.Surface(round(L * e), round(A * e)); c = s.getCanvas(); c.scale(e, e)
    n = max(j for j in range(8) if f >= INI[j])
    (cena_resultado if RES <= f < INI[6] else CENAS[n])(c, f)
    return s


# ---------- saída ----------
def trecho(a, b, saida):
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{int(L * E)}x{int(A * E)}', '-r', str(FPS), '-i', '-',
                           '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-threads', '2',
                           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', saida], stdin=subprocess.PIPE)
    for f in range(a, b): ff.stdin.write(desenha(f).toarray(colorType=skia.kRGBA_8888_ColorType).tobytes())
    ff.stdin.close()
    if ff.wait(): raise SystemExit(f'ffmpeg falhou em {saida}')


def main():
    import som
    som.faz(Q / 'som.wav')
    lotes = list(range(0, TOTAL, 90)) + [TOTAL]; partes = [Q / f'r{a:05d}.mp4' for a in lotes[:-1]]
    def fila(n):
        for j in range(n, len(partes), 4): trecho(lotes[j], lotes[j + 1], str(partes[j]))
    ps = [Process(target=fila, args=(n,)) for n in range(4)]
    for x in ps: x.start()
    for x in ps: x.join()
    assert all(x.exitcode == 0 for x in ps), 'um dos trechos falhou'
    junta(partes); desenha(p(0, 'editado') + 24).makeImageSnapshot().save(str(AQUI / 'capa.jpg'), skia.kJPEG)


def junta(partes):
    (Q / 'partes.txt').write_text(''.join(f"file '{x.name}'\n" for x in partes)); saida = AQUI / 'reel.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-i', str(Q / 'partes.txt'), '-i', str(Q / 'som.wav'), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', str(saida)], check=True)
    n = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-count_packets', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(saida)], text=True)
    assert int(n.strip(', \n')) == TOTAL, f'esperava {TOTAL} quadros, saiu {n}'


if __name__ == '__main__':
    if sys.argv[2:]:
        for n in map(int, sys.argv[2:]): desenha(n).makeImageSnapshot().save(str(Q / f'teste_{n}.jpg'), skia.kJPEG)
    else: main()
