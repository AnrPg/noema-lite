#!/usr/bin/env python3
"""A 3D model for a minigame, made in Blender from a recipe, as a DRAFT the learner must approve (docs/INTERACTIVE_GAMEKIT.md "Models"):

  python3 model_new.py SUBJECT_DIR ACTIVITY_ID KEY RECIPE.py --what "what it shows: its parts, sizes, animations, the source checked"

RECIPE.py is Python for Blender (bpy): it builds the scene in an empty file — meshes, materials, and animation clips as actions
(each action's name is a clip the game plays: model.play('beat')). Real sizes in metres, y up in the game (Blender's z up is
turned by the glTF export). This script:
  1. finds Blender's Python module (bpy), and installs it the first time into ~/.cache/noema-bpy (pip, ~430 MB download, ~1 GB);
  2. runs the recipe and exports activities/<id>/models/<KEY>.glb (glTF binary, its animations, modifiers applied);
  3. puts it in the activity's entry in activities/activities.json — "models": {KEY: {file, version, what}} — as version N+1,
     NOT approved (make_pack.py and the app refuse a pack with a model the learner has not approved in exactly this version);
  4. draws it as the app will (the game kit's three.js, model_preview.js): four views and each clip at 0, ¼, ½, ¾ of its length,
     into activities/<id>/models/<KEY>.v<N>/ — and prints the review for the learner.

Then — ALWAYS — show the learner those pictures and say what the model is (the --what text: parts, sizes, what moves), and wait.
Change the recipe and run this again for every change they ask for (a new version each time, and tell them "version N is ready
for review"). Only on the learner's explicit yes to version N: python3 model_approve.py SUBJECT_DIR ACTIVITY_ID KEY N."""
import hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.expanduser('~'), '.cache', 'noema-bpy')
KEY_RE = r'[a-z][a-z0-9-]{0,30}'
MODEL_MAX = 2 * 1024 * 1024

EXPORT = r'''
import sys, os, runpy
sys.path.insert(0, {cache!r})
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
runpy.run_path({recipe!r}, run_name='__main__')
bpy.ops.export_scene.gltf(filepath={out!r}, export_format='GLB', export_animations=True, export_apply=True, export_yup=True,
                          export_animation_mode='ACTIONS')
print('NOEMA-EXPORT-OK')
'''


def have_bpy():
    r = subprocess.run([sys.executable, '-c', f'import sys; sys.path.insert(0, {CACHE!r}); import bpy; print(bpy.app.version_string)'],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def ensure_bpy():
    v = have_bpy()
    if v: return v
    print('… installing Blender as a Python module (bpy, ~430 MB download) into ' + CACHE + ' — once per machine')
    os.makedirs(CACHE, exist_ok=True)
    r = subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', '--target', CACHE, 'bpy'])
    v = have_bpy() if r.returncode == 0 else None
    if not v: sys.exit('✗ Blender (bpy) could not be installed: pip install bpy needs a Python version Blender publishes (3.11, 3.13) and the network')
    return v


def main():
    a = [x for x in sys.argv[1:]]
    what = None
    if '--what' in a:
        i = a.index('--what'); what = a[i + 1] if i + 1 < len(a) else None; del a[i:i + 2]
    if len(a) != 4: print(__doc__); sys.exit(1)
    sdir, aid, key, recipe = a
    if not re.fullmatch(KEY_RE, key): sys.exit('✗ the key is lower-case letters, digits and - (a letter first, at most 31)')
    if not os.path.isfile(recipe): sys.exit(f'✗ {recipe}: not found')
    rp = os.path.join(sdir, 'activities', 'activities.json')
    reg = json.load(open(rp, encoding='utf-8'))
    item = next((x for x in reg.get('items', []) if x.get('id') == aid), None)
    if not item: sys.exit(f'✗ {aid} is not in activities.json')
    if item.get('runtime') != 'html-app@1': sys.exit(f'✗ {aid} is a {item.get("runtime")} activity: only a mini-app (html-app@1) has models')
    models = item.setdefault('models', {})
    old = models.get(key) or {}
    if not what and not old.get('what'): sys.exit('✗ --what "…" is required: what the model shows (parts, sizes, what moves) and the source it was checked against')
    ver = int(old.get('version') or 0) + 1
    mdir = os.path.join(sdir, 'activities', aid, 'models')
    os.makedirs(mdir, exist_ok=True)
    out = os.path.join(mdir, f'{key}.glb')
    print('✓ Blender ' + ensure_bpy())
    r = subprocess.run([sys.executable, '-c', EXPORT.format(cache=CACHE, recipe=os.path.abspath(recipe), out=os.path.abspath(out))],
                       capture_output=True, text=True)
    if 'NOEMA-EXPORT-OK' not in r.stdout:
        sys.exit('✗ the recipe or the export failed:\n' + (r.stderr or r.stdout)[-3000:])
    b = open(out, 'rb').read()
    if b[:4] != b'glTF': sys.exit('✗ the export is not a .glb file')
    if len(b) > MODEL_MAX: print(f'⚠ {len(b) // 1024} KB: a model may have at most {MODEL_MAX // 1048576} MB (fewer polygons, smaller textures, decimate)')
    entry = {'file': f'activities/{aid}/models/{key}.glb', 'version': ver, 'what': what or old.get('what'),
             'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b)}
    if old.get('approved'): entry['history'] = (old.get('history') or []) + [old['approved']]   # earlier approvals stay on record
    elif old.get('history'): entry['history'] = old['history']
    models[key] = entry   # no "approved": a draft until the learner says yes to THIS version
    json.dump(reg, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    pdir = os.path.join(mdir, f'{key}.v{ver}')
    r = subprocess.run(['node', os.path.join(HERE, 'model_preview.js'), out, pdir], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0: print('⚠ the pictures could not be drawn:\n' + (r.stderr or '')[-1500:])
    clips = []
    try: clips = json.load(open(os.path.join(pdir, 'info.json'), encoding='utf-8')).get('clips', [])
    except Exception: pass
    print(f'\n✓ {key} version {ver} (DRAFT, not approved): {entry["file"]}, {len(b) // 1024} KB, clips: {", ".join(c["name"] for c in clips) or "none"}')
    print('\nNOW show the learner the pictures in ' + pdir + ' and this, then WAIT for their answer:')
    print(f'  Model "{key}", version {ver}, ready for review. What it is: {entry["what"]}')
    for c in clips: print(f'  Animation "{c["name"]}": {c["duration"]:.2f} s')
    print('  Is it right, or what should change?')
    print(f'\nA change → edit the recipe, run this again (version {ver + 1}). Their yes to version {ver} → python3 model_approve.py {sdir} {aid} {key} {ver}')


if __name__ == '__main__':
    main()
