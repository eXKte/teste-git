"""Som do comercial (20 s): a música (musica.py) e os efeitos de papel, toque, impacto e vento, feitos de ruído filtrado."""
import wave
import numpy as np

import musica

SR, DUR = 48000, 20
rng = np.random.default_rng(7)
seco, reverb = np.zeros((2, SR * DUR)), np.zeros((2, SR * DUR))
tempo = lambda d: np.arange(int(d * SR)) / SR


def poe(som, t, vol=1.0, pan=0.0, eco=0.0):
    i = int(t * SR)
    som = som[: SR * DUR - i] * vol
    lados = np.stack([som * np.sqrt((1 - pan) / 2), som * np.sqrt((1 + pan) / 2)]) * 1.41
    seco[:, i:i + len(som)] += lados
    reverb[:, i:i + len(som)] += lados * eco


def filtra(x, lo=0.0, hi=24000.0):
    X, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / hi) ** 6) * (1 if not lo else np.sqrt(1 - 1 / (1 + (f / lo) ** 6))), len(x))


ruido = lambda d, lo, hi: (lambda x: x / np.abs(x).max())(filtra(rng.standard_normal(int(d * SR)), lo, hi))


def baque(d=.35, f=46): t = tempo(d); return np.sin(2 * np.pi * (f * t + 1.6 * (1 - np.exp(-t * 40)))) * np.exp(-t * 13) + ruido(d, 80, 900) * np.exp(-t * 38) * .5
def pancada(d=2.2): t = tempo(d); return np.tanh(2 * np.sin(2 * np.pi * (32 * t + 4 * (1 - np.exp(-t * 14)))) * np.exp(-t * 2.8)) + ruido(d, 50, 1100) * np.exp(-t * 7) * .6
def toque(): t = tempo(.06); return ruido(.06, 500, 3800) * np.exp(-t * 130) + .5 * ruido(.06, 120, 700) * np.exp(-t * 70)
def encaixe(): t = tempo(.16); return ruido(.16, 700, 5200) * (np.exp(-t * 95) + .7 * np.exp(-((t - .045) * 170) ** 2))
def vento(d=.4, lo=250, hi=2600): t = tempo(d) / d; return ruido(d, lo, hi) * np.sin(np.pi * t ** .8) ** 2
def sobe(d, p=2.5): t = tempo(d) / d; return (ruido(d, 60, 500) * (1 - t) + ruido(d, 350, 3200) * t) * t ** p
def folha(d=.5):
    """Papel: chiado agudo quebrado em estalinhos irregulares."""
    t = tempo(d) / d; graos = np.interp(tempo(d), np.linspace(0, d, int(d * 90)), rng.random(int(d * 90)) ** 3)
    return ruido(d, 1100, 7500) * (graos + .12) * np.sin(np.pi * t) ** 1.2


# caderno: pousa, a capa abre, os desenhos saltam, a câmera entra na folha
poe(baque(), 0, .7, eco=.15)
poe(folha(.75), .92, .75, -.3, .1); poe(vento(.7), 1.2, .3, .2, .1); poe(vento(.8, 150, 1500), 1.75, .4)

# Dany: o celular sobe, os toques, a lista abre
poe(vento(.3), 2.5, .28); poe(baque(.2), 2.68, .25)
for t in (3, 3.75, 4, 4.25, 4.75): poe(toque(), t, 1, .1, .08)
poe(vento(.35, 300, 2000), 4.8, .22)

# EasyTech: a página vira, o texto bate, as peças encaixam, o PC liga
poe(folha(.6), 5.3, .9, -.2, .1)
for t in (5.6, 5.7, 5.8): poe(baque(.25), t, .4, eco=.1)
for t in (6.95, 7.55, 8.15): poe(encaixe(), t, .5, .2, .15); poe(baque(.2), t, .35)
v = tempo(1.0); poe(ruido(1.0, 90, 700) * np.minimum(1, v * 2.5) * np.minimum(1, (1 - v) * 4), 8.2, .16)

# tudo é sugado; "nem isto"; o mergulho até o clarão
poe(sobe(1.0, 2), 9, .6, eco=.15); poe(folha(.8), 9.05, .35, -.2)
poe(pancada(2.0), 10, .8, eco=.35); poe(baque(), 10.13, .5, eco=.2)
poe(sobe(2.5, 2.2), 11, .7, eco=.2)
poe(pancada(2.4), 13.5, .95, eco=.45)

# os três sites; um negócio por corte; a pergunta e o link
poe(vento(.5), 14.2, .35); poe(baque(), 14.55, .4, eco=.1)
for k in range(4): poe(vento(.22), 15.9 + k * .5, .4, (-1) ** k * .4); poe(baque(), 16 + k * .5, .6, eco=.1)
poe(vento(.3), 17.85, .4); poe(pancada(1.4), 18, .6, eco=.3)
poe(toque(), 18.45, 1, eco=.1)


def faz(caminho):
    r = np.arange(int(1.6 * SR)) / SR
    mix = seco.copy()
    for c in range(2):
        ir = filtra(rng.standard_normal(len(r)), 250, 6000) * np.exp(-r * 4.2); ir /= np.sqrt((ir ** 2).sum())
        n = SR * DUR + len(r)
        mix[c] += np.fft.irfft(np.fft.rfft(reverb[c], n) * np.fft.rfft(ir, n), n)[: SR * DUR] * .7
    mix = np.tanh(mix * 2.2)                 # segura os impactos para o papel e os toques aparecerem
    mix[:, -SR // 5:] *= np.linspace(1, 0, SR // 5)
    mix = np.tanh((musica.faz() * 1.5 + mix * .2) * 1.1) * .84      # a música na frente, os efeitos por baixo
    mix[:, -SR // 5:] *= np.linspace(1, 0, SR // 5)
    with wave.open(str(caminho), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix.T * 32767).astype('<i2').tobytes())
