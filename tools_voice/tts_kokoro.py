# Kokoro-82M (Apache-2.0) built-in voices, no cloning: each line in each candidate voice for its speaker.
import json, sys, os, soundfile as sf, numpy as np
from kokoro import KPipeline
lines = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
V = {'m': os.environ.get('MV', 'hm_omega,hm_psi').split(','), 'f': os.environ.get('FV', 'hf_alpha,hf_beta').split(',')}
pipe = KPipeline(lang_code=os.environ.get('LANG_CODE', 'b'))            # English text; the Hindi-trained voices give the Indian English accent
for l in lines:
    for v in V[l['spk']]:
        a = np.concatenate([np.asarray(x.audio) for x in pipe(l['text'], voice=v, speed=float(os.environ.get('SPEED', '0.92')))])
        sf.write(f"{out}/{l['id']}_{v}.wav", a, 24000); print('done', l['id'], v, round(len(a) / 24000, 2), flush=True)
