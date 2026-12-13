# BlendKit CC0 assets (user, 2026-12-13: "use everything from blendkit_cc0_previews.jpg").
# All are licence cc_zero + is_free; downloaded at render time (no key needed), appended as-is: place/scale only.
# Credits: Free poly (scans, detective room/desk, old office desk), Mad Lobster Workshop / Dolzall (documents).
import bpy, os, subprocess, json, uuid

DL = {  # short name -> BlendKit download id
    'detective_room': '734beca5-06d7-4024-b4c6-0a0be6032637', 'detective_desk': '2b97f9f5-b283-4316-b07c-55e07aab1f1c',
    'old_office_desk': 'd82eb717-8733-4ad4-a663-e8e7a58d9568', 'docs_large': '5ce8b0dc-e8c5-439f-be88-3390a59bc687',
    'docs_clipped': '070a0c56-f9ea-48b7-9579-e1a1e0a0dcb7', 'docs_small': '1bad1c97-ac86-4761-844e-6fea4cecc791',
    'bld_a': '55213024-635f-4d63-a3fd-630bf021f54e', 'bld_b': '2217de43-d5f0-4ec9-b736-e9b87fe02a89',
    'bld_street': '1f8320b1-bc06-48e2-a5a6-587c989c896a', 'bld_02': 'daac755b-dc77-4a8c-b44d-53f26eaac250',
    'brick_a': '33f515da-e224-4f3d-85ea-c7ff7ff2cfb6', 'brick_b': '9c76d5ad-24d4-41e6-83e6-ba22d4d1d9f7',
    'windows_a': '9473caa9-bd22-4aaa-a6bb-baf0aea3d76a', 'windows_03': '0ee08d98-e82e-4141-a621-9093eb601e33',
    'red_door': '1a09a88d-ac50-4a3c-9688-8eb459b56fd0', 'metal_door': 'a0eab0f0-1353-4a0d-a1d6-c221f4a8bd68',
    'brick_windows': '9458f381-9b6b-4736-9e1c-40d473ccfb71', 'cobble_med': '8c4660e4-50c7-465f-a23a-9d8275924f84',
    'cobble_small': 'b86bb56c-9091-4738-af89-7b6c08c11c4b', 'cobble_road': '5574912d-4554-44f0-9ac8-990ca7290409',
    'cobble_square': 'e356b09d-8dc2-4d6b-8e41-82124b02b42c', 'street_road': 'ea5fe84d-a548-4820-bf5e-5b99eec23235',
    'street_floor': '13e94c25-39a4-45be-a780-bc6ed73d1d56', 'manhole': '6a5cb145-1c21-490a-a387-064ad7b21c4d',
}

def path(name, cache):
    dst = os.path.join(cache, 'blendkit', name + '.blend')
    if os.path.exists(dst) and os.path.getsize(dst) > 1000: return dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for _ in range(5):
        try:
            r = subprocess.run(['curl', '-4', '-s', '-m', '60', '-w', '\n%{http_code}', '-A', 'blenderkit/3.12 (Blender 4.5)',
                                f'https://www.blendkit.com/api/v1/downloads/{DL[name]}/?scene_uuid={uuid.uuid4()}'], capture_output=True, text=True).stdout
            body, code = r.rsplit('\n', 1)
            if code != '200': print('[isd] blendkit http', code, body[:300].replace('\n', ' '), flush=True)
            j = json.loads(body)
            if subprocess.run(['curl', '-4', '-s', '-f', '-m', '900', '-o', dst + '.part', j['filePath']]).returncode == 0:
                os.replace(dst + '.part', dst); return dst
        except Exception as e:
            print('[isd] blendkit retry', name, e, flush=True)
    raise RuntimeError('blendkit download failed: ' + name)

def load(name, cache, drop=()):
    """append every mesh object of the asset; transforms baked, hidden (sources for place()). drop: name substrings to leave out"""
    with bpy.data.libraries.load(path(name, cache), link=False) as (src, dst):
        dst.objects = list(src.objects)
    keep = []
    for o in dst.objects:
        if o is None: continue
        if o.type != 'MESH' or any(s.lower() in o.name.lower() for s in drop):
            continue
        bpy.context.scene.collection.objects.link(o); keep.append(o)
    bpy.context.view_layer.update()
    for o in keep:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw; o.hide_render = True; o.hide_viewport = True
    for o in [o for o in dst.objects if o is not None and o not in keep and o.users == 0]:
        bpy.data.objects.remove(o)
    print('[isd] blendkit', name, len(keep), 'meshes', flush=True)
    return keep
