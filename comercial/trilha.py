"""Trilha e efeitos do comercial, sintetizados do zero (120 BPM, 20 s)."""
import wave
import numpy as np

SR, DUR = 48000, 20
rng = np.random.default_rng(7)
seco, reverb = np.zeros((2, SR * DUR)), np.zeros((2, SR * DUR))
N = lambda m: 440 * 2 ** ((m - 69) / 12)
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


def bumbo(f=48, d=.32): t = tempo(d); return np.tanh(2.2 * np.sin(2 * np.pi * (f * t + 5 * (1 - np.exp(-t * 32)))) * np.exp(-t * 9))
def palma(): t = tempo(.22); return ruido(.22, 900, 7000) * (np.exp(-t * 26) + .6 * np.exp(-((t - .012) * 300) ** 2))
def chimbal(d=.05): t = tempo(d); return ruido(d, 7000, 16000) * np.exp(-t * 80)
def marimba(m, d=.5): t = tempo(d); f = N(m); return (np.sin(2 * np.pi * f * t) + .35 * np.sin(8 * np.pi * f * t) * np.exp(-t * 30)) * np.exp(-t * 8) * np.minimum(1, t * 900)
def grave(m, d): t = tempo(d); x = sum(np.sin(2 * np.pi * N(m) * k * t) / k for k in range(1, 6)); return np.tanh(x) * np.minimum(1, t * 200) * np.minimum(1, (d - t) * 60)
def estalo(m): t = tempo(.09); return np.sin(2 * np.pi * (N(m) * t + 14 * (1 - np.exp(-t * 60)))) * np.exp(-t * 45)
def pancada(d=2.2): t = tempo(d); return np.tanh(3 * np.sin(2 * np.pi * (34 * t + 7 * (1 - np.exp(-t * 14)))) * np.exp(-t * 2.4)) + ruido(d, 60, 1800) * np.exp(-t * 9) * .5
def pad(notas, d, ataque=.05):
    t = tempo(d); x = sum(np.sin(2 * np.pi * N(m) * (1 + e) * k * t + k * m) / k ** 1.6 for m in notas for e in (-.003, .003) for k in (1, 2, 3, 4))
    return x / len(notas) * np.minimum(1, t / ataque) * np.minimum(1, (d - t) / .12)
def sobe(d, p=2.5): t = tempo(d) / d; return (ruido(d, 200, 1500) * (1 - t) + ruido(d, 1500, 11000) * t) * t ** p
def passa(d=.4): t = tempo(d) / d; return ruido(d, 500, 6000) * np.sin(np.pi * t) ** 2


# 0-3,5 s  gancho: pancada, tique-taque, a capa abre
poe(pancada(1.4), 0, .75, eco=.3)
for i in range(4): poe(bumbo(), i * .5, .55); poe(chimbal(), i * .5 + .25, .22, .3)
for t, m in ((0, 72), (.25, 72), (.5, 75), (1, 72), (1.25, 72), (1.5, 79)): poe(marimba(m), t, .3, -.2, .3)
poe(passa(.7), 1.95, .5, -.4, .2)
for i, m in enumerate((72, 76, 79, 84, 88)): poe(marimba(m), 2 + i * .125, .3, i * .15 - .3, .5)
poe(sobe(.75), 2.75, .3)

# 3,5-6,5 s  Dany: marimba saltitante; cada toque na tela tem som
for b in range(6):
    t = 3.5 + b * .5
    poe(bumbo(), t, .75); poe(chimbal(), t + .25, .25, .3); poe(chimbal(.03), t + .125, .1, -.3)
    if b % 2: poe(palma(), t, .4, eco=.2)
    raiz = (48, 48, 45, 45, 41, 43)[b]
    poe(grave(raiz - 12, .2), t, .3); poe(grave(raiz, .1), t + .375, .22)
    for k, g in enumerate((12, 16, 19, 24)): poe(marimba(raiz + 12 + g - (1 if raiz == 45 and g == 16 else 0), .3), t + k * .125, .2, (-1) ** k * .4, .25)
for t, m in ((4, 76), (4.75, 84), (5, 86), (5.25, 88), (5.75, 91)): poe(estalo(m), t, .55, .1, .3)

# 6,5-10 s  EasyTech: a página vira, batida mecânica; cada carimbo é uma martelada
poe(passa(.45), 6.35, .7, -.2, .2); poe(pancada(1.0), 6.5, .8, eco=.3)
for b in range(7):
    t = 6.5 + b * .5
    poe(bumbo(52), t, .75); poe(chimbal(), t + .25, .3, .3); poe(chimbal(.03), t + .375, .16, -.3)
    if b % 2: poe(palma(), t, .45, eco=.2)
    for k in range(4): poe(grave((33, 33, 36, 36, 29, 29, 31)[b], .09), t + k * .125, .3)
    if b > 1: poe(marimba((69, 72, 76, 72, 77, 79, 83)[b], .3), t + .125, .22, .3, .4)
martelo = lambda: (lambda t: (np.sin(2 * np.pi * 1870 * t) + .7 * np.sin(2 * np.pi * 2930 * t)) * np.exp(-t * 28))(tempo(.3))
for t in (7.95, 8.55, 9.15): poe(martelo(), t, .22, .2, .5); poe(bumbo(80, .12), t, .4)

# 10-11,5 s  tudo é sugado; "nem isto"
t = tempo(1.0); poe(np.sin(2 * np.pi * 700 * (1 - np.exp(-3 * t)) / 3) * (1 - t) * .5, 10, .5, eco=.5)
poe(sobe(1.0, 3), 10, .6, eco=.2)
poe(pancada(2.4), 11, 1, eco=.5)
poe(pad((33, 40, 45), 3.5, .4), 11, .3, eco=.4)

# 11,5-14,5 s  mergulho: pulso que acelera até o clarão
t = 11.5
while t < 14.35: poe(bumbo(42, .25), t, .35 + .4 * (t - 11.5) / 3); t += max(.11, .5 - .14 * (t - 11.5))
poe(sobe(3.0, 3), 11.5, .75, eco=.2)
g = tempo(2.95); poe(np.sin(2 * np.pi * np.cumsum(55 * 2 ** (g / 2.95 * 3)) / SR) * (g / 2.95) ** 2, 11.5, .22, eco=.4)

# 14,5-20 s  luz: acordes cheios, fechamento em dó
poe(pancada(2.6), 14.5, 1.1, eco=.6)
acordes = ((14.5, .5, (57, 60, 64, 69), 33), (15, 1, (53, 57, 60, 65), 29), (16, 1, (55, 59, 62, 67), 31), (17, 1, (57, 60, 64, 72), 33), (18, 1, (53, 57, 60, 69), 29), (19, 1, (48, 55, 64, 72), 36))
for t, d, notas, raiz in acordes:
    poe(pad(notas, d), t, .34, eco=.35)
    if t < 19:
        for k in range(int(d * 8)): poe(marimba(notas[k % 4] + 12, .3), t + k * .125, .17, (-1) ** k * .5, .4)
        for k in range(int(d * 4)): poe(grave(raiz, .2), t + k * .25, .3)
        if t >= 15:
            for k in range(2): poe(bumbo(), t + k * .5, .8); poe(chimbal(), t + k * .5 + .25, .28, .3)
            poe(palma(), t + .5, .45, eco=.25)
poe(passa(), 15.15, .5, .4); poe(passa(), 17.3, .5, -.4); poe(pancada(1.0), 17.5, .5, eco=.3)
poe(bumbo(), 19, .9); poe(grave(36, .9), 19, .3); poe(marimba(84, 1), 19, .35, eco=.8)


def faz(caminho):
    r = np.arange(int(1.6 * SR)) / SR
    mix = seco.copy()
    for c in range(2):
        ir = filtra(rng.standard_normal(len(r)), 250, 6000) * np.exp(-r * 4.2); ir /= np.sqrt((ir ** 2).sum())
        n = SR * DUR + len(r)
        mix[c] += np.fft.irfft(np.fft.rfft(reverb[c], n) * np.fft.rfft(ir, n), n)[: SR * DUR] * .7
    mix = np.tanh(mix * .8)
    mix[:, -SR // 5:] *= np.linspace(1, 0, SR // 5)
    mix *= .66 / np.abs(mix).max()
    with wave.open(str(caminho), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix.T * 32767).astype('<i2').tobytes())
