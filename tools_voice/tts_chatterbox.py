# Chatterbox (Resemble AI, MIT) voice clone on CPU: one wav per line, sharded across jobs.
import json, os, sys, time, torch, torchaudio
from chatterbox.tts import ChatterboxTTS
lines = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
sh, ns = int(os.environ.get('SHARD', 0)), int(os.environ.get('NSHARDS', 1))
only = [x for x in os.environ.get('ONLY', '').split(',') if x]
todo = [l for i, l in enumerate(lines) if (l['id'] in only if only else i % ns == sh)]
torch.set_num_threads(4); torch.manual_seed(1234)
m = ChatterboxTTS.from_pretrained(device='cpu')
ex, cfg, takes = float(os.environ.get('EXAG', 0.6)), float(os.environ.get('CFG', 0.5)), int(os.environ.get('TAKES', 1))
ref = 'in/reference.wav'
for l in todo:
    for t in range(takes):
        t0 = time.time(); torch.manual_seed(1234 + t)
        wav = m.generate(l['text'], audio_prompt_path=ref, exaggeration=ex, cfg_weight=cfg)
        fn = f"{out}/{l['id']}" + (f"_t{t}" if takes > 1 else '') + '.wav'
        torchaudio.save(fn, wav, m.sr); print('done', l['id'], t, round(wav.shape[-1] / m.sr, 2), 's in', round(time.time() - t0, 1), 's', flush=True)
