"""Música do comercial: "Fork and Spoon", de Kevin MacLeod (incompetech.com), CC BY 4.0, reeditada em cima dos cortes do vídeo.

A faixa tem 120 BPM exatos: uma batida = 0,5 s, a mesma grade dos cortes. O crédito é obrigatório e aparece no quadro final.
"""
import subprocess
import urllib.request
from pathlib import Path

import numpy as np

SR, DUR = 48000, 20
URL = 'https://incompetech.com/music/royalty-free/mp3-royaltyfree/Fork%20and%20Spoon.mp3'
ARQ = Path(__file__).parent / 'quadros' / 'fork-and-spoon.mp3'
GRADE = .019    # instante da primeira batida no arquivo


def abre():
    if not ARQ.exists(): urllib.request.urlretrieve(URL, ARQ)
    r = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', str(ARQ), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, '<f4').reshape(-1, 2).T
    assert x.shape[1] > 190 * SR, 'a música veio incompleta'
    return x


def abafa(x, hz):
    f = np.fft.rfftfreq(x.shape[-1], 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / hz) ** 6), x.shape[-1])


def faz():
    """Devolve a música editada (2 x amostras). Os tempos de origem são contados em segundos a partir da GRADE."""
    fonte, m = abre(), np.zeros((2, SR * DUR))

    def trecho(ini, d, onde, sobra=.012):
        """Copia d segundos; entra 12 ms antes do ataque e se cruza com o trecho anterior."""
        a, n = int((ini + GRADE - .012) * SR), int((d + .012 + sobra) * SR)
        x = fonte[:, a:a + n].copy(); r = int(.012 * SR)
        x[:, :r] *= np.linspace(0, 1, r); s = int(sobra * SR); x[:, -s:] *= np.linspace(1, 0, s)
        return x, max(0, int((onde - .012) * SR))

    def poe(x, i): x = x[:, :SR * DUR - i]; m[:, i:i + x.shape[1]] += x

    poe(*trecho(33, 1, 0))                      # gancho: banda no primeiro quadro
    poe(*trecho(34.5, 4.5, 1))                  # a parada enquanto o caderno abre; a banda volta na Dany (2,5 s)
    # EasyTech (5,5 s); aos 9 s o disco freia, o tom cai e tudo some até o golpe dos 10 s
    x, i = trecho(46, 4.5, 5.5); a, b = int(3.512 * SR), int(4.4 * SR)
    u = np.linspace(0, 1, b - a); pos = a + np.cumsum((1 - u) ** 1.3)
    x[:, a:b] = np.stack([np.interp(pos, np.arange(len(c)), c) for c in x]) * np.minimum(1, (1 - u) * 5); x[:, b:] = 0
    poe(x, i)
    # mergulho (10,5 s): a música vem de longe, abafada, e se abre até a banda voltar no clarão (13,5 s)
    x, i = trecho(131, 5.5, 10.5); n = int(3 * SR); u = np.linspace(0, 1, n)
    abre_ = u ** 3; x[:, :n] = (abafa(x, 260)[:, :n] * 1.6 * (1 - abre_) + x[:, :n] * abre_) * np.minimum(1, u * 3)
    poe(x, i)
    for k in range(4): poe(*trecho(108 + k * .5, .3, 16 + k * .5, .07))      # um ataque seco por negócio
    poe(*trecho(189.5, 1.9, 18))                # o final da própria música: último acorde aos 19 s
    return m / np.abs(m).max()
