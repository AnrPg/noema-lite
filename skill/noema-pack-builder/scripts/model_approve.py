#!/usr/bin/env python3
"""Record the learner's approval of one version of a minigame's 3D model (docs/INTERACTIVE_GAMEKIT.md "Models"):

  python3 model_approve.py SUBJECT_DIR ACTIVITY_ID KEY VERSION

Run it ONLY after the learner saw that version's pictures (model_new.py) and said, in their own words, that it is right. It
records {version, sha256 of the .glb, at, by: "learner"} in the activity's entry; make_pack.py and the app accept the model
only while the file is exactly the approved one — any later change (model_new.py) makes it a draft again."""
import datetime, hashlib, json, os, sys


def main():
    if len(sys.argv) != 5: print(__doc__); sys.exit(1)
    sdir, aid, key, ver = sys.argv[1:]
    rp = os.path.join(sdir, 'activities', 'activities.json')
    reg = json.load(open(rp, encoding='utf-8'))
    item = next((x for x in reg.get('items', []) if x.get('id') == aid), None)
    m = ((item or {}).get('models') or {}).get(key)
    if not m: sys.exit(f'✗ {aid} has no model {key} (python3 model_new.py first)')
    if str(m.get('version')) != ver: sys.exit(f'✗ the model {key} is at version {m.get("version")}, not {ver}: approve the version the learner saw')
    f = os.path.join(sdir, m['file'])
    if not os.path.isfile(f): sys.exit(f'✗ {m["file"]} is missing')
    sha = hashlib.sha256(open(f, 'rb').read()).hexdigest()
    if sha != m.get('sha256'): sys.exit(f'✗ {m["file"]} changed after model_new.py made version {ver}: run model_new.py again and show the new version')
    m['approved'] = {'version': m['version'], 'sha256': sha, 'at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'by': 'learner'}
    json.dump(reg, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'✓ {key} version {ver} approved by the learner: the activity may use it (three(...).model({key!r}))')


if __name__ == '__main__':
    main()
