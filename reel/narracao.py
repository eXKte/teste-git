"""Narração do Reel: grava duas tomadas de cada fala, fica com a melhor e guarda o tempo de cada palavra em quadros/voz.json.

  python narracao.py "<modelo>" "<como se pronuncia>"
Requer: pip install qwen-tts kokoro faster-whisper soundfile. A voz não é de ninguém: nasce de uma voz sintética brasileira (Kokoro)
e ganha entonação na Qwen3-TTS (as duas têm licença Apache 2.0).
"""
import difflib
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

Q = Path(__file__).parent / 'quadros'
MODELO = sys.argv[1]
FALAS = ['Esse vídeo não foi editado. Foi escrito.',
         f'A gente mandou uma frase pro {MODELO}.',
         'Quinze minutos depois, tinha um comercial inteiro.',
         'Sem câmera. Sem programa de edição. Cada quadro é código. São mil e duzentos.',
         'Aí foi só conversar. O computador saiu cortado? Ele consertou. Faltou música? Ele colocou.',
         'Olha como ficou.',
         'E esse vídeo que você tá vendo agora? Também é código. Até essa voz.',
         'E você, pediria o quê?']
REF = 'Bom dia, gente! Hoje de tarde eu tive uma ideia diferente: editar o vídeo de verdade, direto do meu computador.'
NUM = dict(zip('0123456789', 'zero um dois três quatro cinco seis sete oito nove'.split()))
falado = lambda s: re.sub(r'(\d)\.(\d)', lambda m: f'{NUM[m[1]]} ponto {NUM[m[2]]}', s)
limpa = lambda s: re.sub(r'[^\w ]', '', s.lower())


def em16k(a):
    x, sr = sf.read(a, dtype='float32'); return np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype('float32')


def grava():
    import torch
    from kokoro import KPipeline
    from qwen_tts import Qwen3TTSModel
    sf.write(Q / 'ref.wav', np.concatenate([x[2] for x in KPipeline(lang_code='p', repo_id='hexgrad/Kokoro-82M')(REF, voice='pm_santa')]), 24000)
    m = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cpu', dtype=torch.float32)
    voz = m.create_voice_clone_prompt(ref_audio=str(Q / 'ref.wav'), ref_text=REF)
    for n, s in enumerate(FALAS):
        for tomada in range(2):
            if (Q / f'fala{n}_{tomada}.wav').exists(): continue          # para regravar, apague o arquivo
            torch.manual_seed(10 * n + tomada + 100); w, sr = m.generate_voice_clone(text=falado(s.replace(MODELO, sys.argv[2])), language='Portuguese', voice_clone_prompt=voz, max_new_tokens=40 + 2 * len(s))   # o limite corta tomada que dispara
            sf.write(Q / f'fala{n}_{tomada}.wav', w[0], sr); print('fala', n, tomada, round(len(w[0]) / sr, 2), flush=True)


def escolhe():
    """Fica com a tomada que o reconhecedor entende melhor; devolve [(arquivo, [[palavra na tela, ini, fim]])]."""
    from faster_whisper import WhisperModel
    ouve = WhisperModel('small', device='cpu', compute_type='int8'); saida = []
    for n, s in enumerate(FALAS):
        op = []
        for a in sorted(Q.glob(f'fala{n}_*.wav')):
            ws = [w for g in ouve.transcribe(em16k(a), language='pt', word_timestamps=True, initial_prompt=falado(s))[0] for w in g.words]
            dito = [limpa(w.word).strip() for w in ws]; alvo = limpa(falado(s)).split()
            sm = difflib.SequenceMatcher(None, alvo, dito); op.append((sm.ratio(), a, ws, sm, ' '.join(dito)))
        nota, a, ws, sm, dito = max(op, key=lambda o: o[0]); print(n, round(nota, 2), a.name, '|', dito, flush=True)
        alvo = limpa(falado(s)).split(); t = [None] * len(alvo)
        for i, j, k in sm.get_matching_blocks():
            for q in range(k): t[i + q] = (ws[j + q].start, ws[j + q].end)
        for i in range(len(t)):                                          # palavra que o reconhecedor não casou: divide o vão entre as vizinhas
            if t[i] is None:
                f = next((j for j in range(i, len(t)) if t[j]), len(t)); ini = t[i - 1][1] if i else 0; fim = t[f][0] if f < len(t) else ws[-1].end
                t[i] = (ini, ini + (fim - ini) / (f - i))
        pal, i = [], 0
        for w in s.split():
            q = len(limpa(falado(w)).split()); pal.append([w, round(t[i][0], 3), round(t[i + q - 1][1], 3)]); i += q
        assert i == len(alvo); saida.append((a.name, pal))
    agenda(saida)


def agenda(falas):
    """Põe cada fala no tempo do vídeo, com os cortes de cena sempre em cima da batida (0,5 s)."""
    grade = lambda t: float(np.ceil(t / .5) * .5)
    v, corte = [], 0.0
    for n, (arq, pal) in enumerate(falas):
        ini = corte + (.1 if n else .06); desl = ini - pal[0][1]
        pal = [[w, round(a + desl, 3), round(b + desl, 3)] for w, a, b in pal]
        v.append(dict(arquivo=arq, corte=corte, desloca=desl, palavras=pal))
        corte = grade(pal[-1][2] + .18) + (.5 + 8.5 if n == 5 else 0)      # depois da fala 5 entram 8,5 s de comercial em tela cheia
    v[-1]['fim_video'] = grade(v[-1]['palavras'][-1][2] + 1.3)
    (Q / 'voz.json').write_text(json.dumps(v, ensure_ascii=False, indent=1)); print('duração', v[-1]['fim_video'], 'cortes', [x['corte'] for x in v])


if __name__ == '__main__':
    if '--so-escolhe' not in sys.argv: grava()
    escolhe()
