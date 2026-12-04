"""Reuse native frames only from a certified, unchanged set and render profile."""
import ast
import hashlib
import json
import os
from pathlib import Path


ROOT=Path(__file__).resolve().parent
SCENE_SOURCES={
    'dawn':('station','eva_cloth','celestial','orbital_earth'),
    'flyby':('station','eva_cloth','celestial','orbital_earth'),
    'elevator':('terrain','terrain_detail','regional_detail','guide_panels','elevator','industrial','cloudscape','lift_steel'),
    'rings':('celestial','orbital_earth','ring_particles','ring_volume','ring_profile','saturn'),
    'horizon':('celestial','lensing'),
    'monolith':('celestial','orbital_earth'),
}
SET_ASSETS={'elevator':('valley-cloud-water.vdb',)}


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def record_build(blend,blender_version):
    scripts={p.stem:sha(p) for p in ROOT.glob('*.py')}
    common=('build_scene','geometry','materials')
    # Treat new authoring modules as shared until their consuming sets
    # are explicit. A hand-edited blend without this record also falls back
    # to a global identity.
    known={name for group in SCENE_SOURCES.values() for name in group}|set(common)
    workflow={'check_scene','cloud_data','encode_frames','inspect_sets','production',
              'quality','render_frames','sound','audio_padding','scene_versions'}
    shared=sorted(set(scripts)-known-workflow)+list(common)
    imports={}
    for name in scripts:
        tree=ast.parse((ROOT/(name+'.py')).read_text(encoding='utf-8-sig'))
        dependencies=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom) and node.module:
                dependencies.add(node.module.split('.')[0])
            if isinstance(node,ast.Import):
                dependencies.update(item.name.split('.')[0] for item in node.names)
        imports[name]=dependencies&scripts.keys()
    timeline=json.loads((ROOT/'timeline.json').read_text(encoding='utf-8'))
    shots={}
    for chapter in timeline['shots']:
        name=chapter['id']
        modules=set(shared)
        pending=list(SCENE_SOURCES[name])
        while pending:
            item=pending.pop()
            if item in modules or item not in scripts:
                continue
            modules.add(item)
            pending.extend(imports[item]-modules)
        payload=[blender_version,{k:v for k,v in timeline.items() if k!='shots'},chapter,
                 {k:scripts[k] for k in sorted(modules)}]
        if name in ('dawn','flyby'):
            payload.append(sha(ROOT/'measurements/suit-flight-parts.npz'))
        if name=='rings':
            payload.append(sha(ROOT/'measurements/voyager2-saturn-5km.tab'))
        if name=='elevator':
            payload.append(sha(ROOT/'measurements/alpine-horizon.npz'))
            payload.append(sha(ROOT/'measurements/foreground-lidar.npz'))
            payload.append(sha(ROOT/'measurements/regional-alpine-survey.npz'))
        shots[name]=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    record={'blend_sha256':sha(blend),'blender':blender_version,'sets':shots}
    dest=blend.with_suffix('.sources.json')
    temp=dest.with_suffix('.partial.json')
    temp.write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    temp.replace(dest)
    return record


def identities(blend,render_inputs):
    stamp=sha(blend)
    manifest=blend.with_suffix('.sources.json')
    source=json.loads(manifest.read_text(encoding='utf-8')) if manifest.is_file() else {}
    sets=source.get('sets',{}) if source.get('blend_sha256')==stamp else {}
    result={}
    for name in SCENE_SOURCES:
        # Hash the measured valley cloud only for its consuming scene. The
        # existing common asset signature remains compatible with prior sets.
        extra=''.join(sha(blend.parent/'assets'/file) for file in SET_ASSETS.get(name,()))
        result[name]=hashlib.sha256((sets.get(name,stamp)+render_inputs+extra).encode()).hexdigest()
    return result


def link_finished(source,dest):
    if dest.exists():
        return
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        # Both are under the same profile cache. If hard links are unavailable
        # the job renders normally. Never share partially written files.
        os.link(source,dest)
    except (FileNotFoundError,FileExistsError):
        pass
    except OSError:
        return


def reuse(folder,versions):
    filename='set-versions.json'
    for source in folder.parent.glob('*/'+filename):
        other=source.parent
        if other==folder:
            continue
        previous=json.loads(source.read_text(encoding='utf-8'))
        for shot,version in versions.items():
            if previous.get(shot)!=version:
                continue
            for p in (other/'segments').glob(shot+'-*.mp4'):
                if '.partial' not in p.name:
                    link_finished(p,folder/'segments'/p.name)
            for directory in (other/'frames').glob(shot+'-*'):
                if (folder/'segments'/(directory.name+'.mp4')).is_file():
                    continue
                for left in directory.glob('*_L.exr'):
                    if '.partial' in left.name:
                        continue
                    right=left.with_name(left.name[:-6]+'_R.exr')
                    if right.is_file():
                        for p in (left,right):
                            link_finished(p,folder/'frames'/directory.name/p.name)
                for p in directory.glob('*.png'):
                    if '.partial' not in p.name:
                        link_finished(p,folder/'frames'/directory.name/p.name)
    temp=folder/(filename+'.partial')
    temp.write_text(json.dumps(versions,indent=2),encoding='utf-8')
    temp.replace(folder/filename)
