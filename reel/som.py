"""Som do Reel: narração na frente, música que abaixa quando a voz entra, e os efeitos de ../comercial/trilha.py."""
import json
import sys
import wave
from pathlib import Path

import numpy as np

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parent / 'comercial'))
import musica                                                            # noqa: E402
import trilha as fx                                                      # noqa: E402

SR, Q = 48000, AQUI / 'quadros'
rng = np.random.default_rng(4)


def le(caminho):
    with wave.open(str(caminho)) as w: x = np.frombuffer(w.readframes(-1), '<i2').reshape(-1, w.getnchannels()).T / 32768; sr = w.getframerate()
    n = round(x.shape[1] * SR / sr); X = np.fft.rfft(x); Y = np.zeros((len(x), n // 2 + 1), complex); m = min(X.shape[1], Y.shape[1]); Y[:, :m] = X[:, :m]
    return np.fft.irfft(Y, n) * n / x.shape[1]


def suaviza(x, sobe, desce):
    """Seguidor de volume a 100 Hz: sobe rápido, desce devagar."""
    y, v = np.zeros_like(x), 0.0
    for j, a in enumerate(x): v += (a - v) * (sobe if a > v else desce); y[j] = v
    return y


def faz(caminho):
    import reel as r
    n = round(r.FIM * SR); voz, mus, efe = np.zeros(n), np.zeros((2, n)), np.zeros((2, n)); seg = lambda q: q / 60

    # narração: todas as falas no mesmo volume, sem grave de sala
    for v in r.V:
        x = fx.filtra(le(Q / v['arquivo'])[0], 85, 11500); x = x / np.sqrt((x[np.abs(x) > .02] ** 2).mean()) * .2; x = np.tanh(x * 1.7) / 1.7
        i = round(v['desloca'] * SR); a = max(0, -i); i = max(0, i); x = x[a:a + n - i]; voz[i:i + len(x)] += x
    env = np.sqrt(np.add.reduceat(voz ** 2, np.arange(0, n, 480)) / 480)

    # música: solta no gancho, abafada enquanto se explica, desliga em "faltou música?" e volta inteira
    fonte = musica.abre() * .9
    def toca(de, ate, origem, abafa=0, vol=1.0):
        a, m = round((origem + musica.GRADE - .012) * SR), round((ate - de + .012) * SR); x = fonte[:, a:a + m].copy()
        if abafa: x = musica.abafa(x, abafa) * 1.3
        x[:, :500] *= np.linspace(0, 1, 500); x[:, -500:] *= np.linspace(1, 0, 500); i = max(0, round((de - .012) * SR)); x = x[:, :n - i]; mus[:, i:i + x.shape[1]] += x * vol
    c = [seg(q) for q in r.INI]; res, volta, falta = seg(r.RES), seg(r.MUSICA), seg(r.p(4, 'faltou')) - .05
    toca(0, c[1], 36); toca(c[1], falta, 36 + c[1], 700)
    toca(volta, res, 46); toca(res, res + 3.5, 108)
    com = le(Q.parent.parent / 'comercial' / 'quadros' / 'trilha.wav')[:, 13 * SR:]
    i = round((res + 3.5) * SR); com = com[:, :n - i] * .9; mus[:, i:i + com.shape[1]] += com
    toca(c[6] + 1.9, c[7], 36 + 1.9, 500, .5)
    toca(c[7], c[8], 36 - (c[8] - c[7]), 0, .8)                          # termina onde o vídeo começa: a música emenda na repetição

    def poe(x, t, vol=1.0, pan=0.0):
        i = max(0, round(t * SR)); x = x[:n - i] * vol; efe[0, i:i + len(x)] += x * (1 - max(0, pan)); efe[1, i:i + len(x)] += x * (1 + min(0, pan))
    poe(fx.sobe(.27, 1), 0, .5); poe(fx.pancada(2.0), .26, 1.1)
    esc = seg(r.p(0, 'escrito'))
    def digita(de, ate, passo, vol):
        t = de
        while t < ate: poe(fx.toque(), t, vol * rng.uniform(.6, 1), rng.uniform(-.3, .3)); t += passo * rng.uniform(.7, 1.3)
    digita(esc - .2, esc + .45, .035, .5); poe(fx.vento(.45), esc - .25, .5)
    digita(c[1] + .17, c[2] - .4, .075, .4); poe(fx.encaixe(), c[2] - .16, .8)
    che = seg(r.p(2, 'comercial')) - .13; digita(c[2] + .1, che - .25, .06, .22); poe(fx.baque(), che - .22, .7); poe(fx.vento(.4), che - .1, .5); poe(fx.baque(), che + .12, .8)
    for w in ('câmera', 'edição'): poe(fx.vento(.25, 600, 5000), seg(r.p(3, w)), .5); poe(fx.baque(.25), seg(r.p(3, w)) + .16, .7)
    cod, mil = seg(r.p(3, 'cada')), seg(r.p(3, 'mil')); digita(cod, mil - .1, .09, .5); poe(fx.vento(.9, 150, 2500), mil - .1, .9); poe(fx.pancada(1.4), mil + .1, .5)
    poe(fx.encaixe(), c[4] + .06, .7); poe(fx.vento(.35), seg(r.p(4, 'consertou')) - .12, .6); poe(fx.encaixe(), seg(r.p(4, 'consertou')) + .2, .9); poe(fx.encaixe(), falta + .08, .7)
    poe(fx.sobe(.5), volta - .5, .6); poe(fx.pancada(1.2), volta, .6); poe(fx.sobe(.5), res - .5, .7); poe(fx.pancada(1.2), res, .7)
    for t in (1, 2, 3): poe(fx.vento(.2), res + t - .1, .6); poe(fx.baque(), res + t, .6)
    poe(fx.vento(.6, 150, 2000), c[6], .8); cd = seg(r.p(6, 'código')) - .16; digita(cd, cd + .5, .03, .5); poe(fx.vento(.5), cd, .6)
    poe(fx.encaixe(), c[7], .6); digita(c[7] + .1, c[8] - .5, .11, .35); poe(fx.sobe(.42, 2), c[8] - .42, .6)

    pato = 1 - .74 * np.minimum(1, suaviza(np.minimum(1, env / .06), .5, .06))
    tq = np.arange(n) / 480; g = np.interp(tq, np.arange(len(pato)), pato); gf = np.interp(tq, np.arange(len(pato)), .45 + .55 * pato)
    mix = np.tanh(voz * 1.8 + mus * 1.6 * g + np.tanh(efe * 1.4) * .3 * gf) * .86
    with wave.open(str(caminho), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix.T * 32767).astype('<i2').tobytes())
    q = np.sqrt(np.add.reduceat(voz ** 2, np.arange(0, n, SR // 60)) / (SR / 60)); np.save(Q / 'onda.npy', np.minimum(1, suaviza(q / np.percentile(q, 97), .6, .25)))


if __name__ == '__main__': faz(Q / 'som.wav')
