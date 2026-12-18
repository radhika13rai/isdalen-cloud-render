# IndexTTS2 (bilibili Model Use License): clone + emotion per line. Three variants: plain, emotion vector, emotion description.
import json, os, sys, time
from indextts.infer_v2 import IndexTTS2
lines = json.load(open(sys.argv[1])); out = sys.argv[2]; ref = sys.argv[3]; os.makedirs(out, exist_ok=True)
only = [x for x in os.environ.get('ONLY', '').split(',') if x]
tts = IndexTTS2(cfg_path="checkpoints_2/config.yaml", model_dir="checkpoints_2", use_fp16=False, use_cuda_kernel=False, use_deepspeed=False)
for l in lines:
    if only and l['id'] not in only: continue
    k = l['id']; t0 = time.time()
    for tag, kw in (('plain', {}), ('vec', dict(emo_vector=l['vec'], use_random=False)), ('emo', dict(emo_alpha=0.6, use_emo_text=True, emo_text=l['emo'], use_random=False))):
        try: tts.infer(spk_audio_prompt=ref, text=l['text'], output_path=f"{out}/{k}_{tag}.wav", **kw); print('done', k, tag, round(time.time() - t0), 's', flush=True)
        except Exception as e: print('ERR', k, tag, repr(e), flush=True)
