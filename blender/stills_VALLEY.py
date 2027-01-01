# Isdal v5, Batch A stills (2026-12-31): Ice Valley shots 2-8 and title shots 16-17; batch B: 9, 10, 18, 19, 32, 33.
# Runs the user's own valley build (scripts/valley.py from the approved shot-1 package, kept encrypted in release
# src-cast as valley.tar.enc and unpacked to $USERCAST/valley) once per shot, with shot 1's settings.
# Poly Haven assets (CC0) are fetched from the Poly Haven API into the cache. Fonts: Montserrat (SIL OFL 1.1).
# cycles.yml: script=stills_VALLEY.py shots="2,3,4" cast=src-cast
import bpy, os, sys, json, subprocess, urllib.request
A = sys.argv[sys.argv.index('--') + 1:]; OUT, CHARS, CACHE, SAMP = A[0], A[1], A[2], int(A[3])
UC = os.environ['USERCAST']; VH = os.path.join(UC, 'valley'); HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(CACHE, 'valley_assets'); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'isdal-research/1.0'}
def get(u, p):
    if os.path.exists(p): return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r, open(p + '.part', 'wb') as f: f.write(r.read())
    os.replace(p + '.part', p)
def ph(kind, a):
    f = json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{a}', headers=UA), timeout=60))
    if kind == 'hdri': get(f['hdri']['2k']['exr']['url'], f'{ASSETS}/hdri/{a}.exr'); return
    res = '2k' if '2k' in f['blend'] else list(f['blend'])[0]; b = f['blend'][res]['blend']
    get(b['url'], f'{ASSETS}/{kind}/{a}/{a}.blend')
    for rel, v in b.get('include', {}).items(): get(v['url'], f'{ASSETS}/{kind}/{a}/{rel}')
for a in ('boulder_01', 'dead_tree_trunk', 'dry_branches_medium_01', 'fern_02', 'grass_medium_01', 'rock_moss_set_01', 'rock_moss_set_02', 'tree_small_02'): ph('models', a)
for a in ('burned_ground_01', 'dry_decay_leaves', 'forest_ground_04'): ph('tex', a)
ph('hdri', 'kloofendal_misty_morning')
for k, ext in (('diff', 'jpg'), ('nor_gl', 'exr')):     # wool_boucle (CC0) textures for the burnt coat scrap, shot 10
    get(f'https://dl.polyhaven.org/file/ph-assets/Textures/{ext}/2k/wool_boucle/wool_boucle_{k}_2k.{ext}', f'{ASSETS}/tex/wool_boucle/textures/wool_boucle_{k}_2k.{ext}')
print('[valley] assets ready', flush=True)

# shot 1's settings (build_shot01.sh), then each shot's own choices
BASE = dict(DECAL='0', SKY='0.6', FOGD='0.055', EXPO='0.0', WET='0.0', WISP='0.22', BACKE='300', ANIM='1', CINE='1', FRAMES='72', FAMY='0.1')
SHOTS = {
    2:  ('valley_push',   dict(FAMILY='0')),                                   # low push through fog over wet boulders
    3:  ('boulder_slide', dict(FAMILY='0')),                                   # side slide along a mossy boulder
    4:  ('boots_behind',  dict(GAIT='1', POSE='walk')),                        # behind the father's boots, girls ahead
    5:  ('father_turn',   dict(GAIT='1', POSE='walk')),                        # father turns off the path
    6:  ('boots_stop',    dict(POSE='stop', WALKANIM='0')),                    # boots stop on wet stone
    7:  ('father_face',   dict(POSE='stop', WALKANIM='0', FACEAUTO='1')),                    # his face, arm out to hold the older girl
    8:  ('over_shoulder', dict(POSE='stop', WALKANIM='0', DECAL='1', OSB='0.5', OSR='0.16')),         # over his shoulder: scorched shape, soft
    16: ('title',         dict(FAMILY='0')),                                   # THE ISDAL WOMAN letters, her figure behind
    17: ('title_w',       dict(FAMILY='0')),                                   # the W's edge at the lens, her coat behind
    # batch B: scorched ground; close shots use the real burned_ground scan (wider burn), not the far-view char sheet
    9:  ('scorch_macro',  dict(FAMILY='0', DECAL='0', BURNRAD='2.4', BOTTLES='1')),            # macro over scorched heather, melted bottles
    10: ('label_scrap',   dict(FAMILY='0', DECAL='0', BURNRAD='2.4')),                         # burnt wool scrap, the label cut out
    18: ('act1_label',    dict(FAMILY='0', DECAL='0', BURNRAD='2.4')),                         # act card ONE woven on a clothing label
    19: ('act1_label_b',  dict(FAMILY='0', DECAL='0', BURNRAD='2.4')),                         # THE ERASURE, the second woven line
    32: ('evid_top',      dict(FAMILY='0', DECAL='0', BURNRAD='2.4', BOTTLES='1', EVPROPS='1')),  # overhead: pill bottle, lunch, two bottles
    33: ('evid_low',      dict(FAMILY='0', DECAL='0', BURNRAD='2.4', BOTTLES='1', EVPROPS='1')),  # ground level: lunch sharp, pill bottle soft
}
want = [int(x) for x in os.environ.get('SHOTS', '').replace(' ', '').replace('_', ',').split(',') if x] or list(SHOTS)
for n in want:
    name, extra = SHOTS[n]
    env = dict(os.environ, **{**BASE, **extra}, VALLEY_HOME=VH, VALLEY_ASSETS=ASSETS, FONTS=os.path.join(HERE, '..', 'scene', 'fonts'),
               V5CAST=os.path.join(HERE, 'v5_cast.py'), FRAMESET='24')
    base = os.path.join(OUT, f'v{n:03d}_{name}')
    print(f'[valley] shot {n} {name}', flush=True)
    r = subprocess.run([bpy.app.binary_path, '-b', '--disable-autoexec', '-noaudio', '--python-exit-code', '1', '-P', os.path.join(VH, 'scripts', 'valley.py'),
                        '--', name, base, '1920', '1080', str(SAMP)], env=env)
    print(f'[valley] shot {n} exit {r.returncode}', flush=True)
