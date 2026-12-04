"""Skip disk turbulence on rays with zero emission in the measured transfer table."""
import hashlib
import json
from pathlib import Path

import bpy


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def prepare(project,scene):
    root=project.parent
    record_path=project.with_suffix('.sources.json')
    proof_path=Path(__file__).with_name('horizon-integration.json')
    if not record_path.is_file() or not proof_path.is_file():
        return False
    record=json.loads(record_path.read_text('utf8'))
    proof=json.loads(proof_path.read_text('utf8'))
    if (bpy.app.version_string!=proof['blender'] or
            record.get('sets',{}).get('horizon') not in proof['horizon_set_signatures'] or
            proof['native_pixels_compared']!=2*4096**2 or proof['changed_pixels']!=0 or
            sha(Path(__file__))!=proof['integration_sha256'] or
            sha(root/'render_frames.py')!=proof['render_worker_sha256'] or
            sha(project)!=record.get('blend_sha256')):
        return False
    for name,digest in proof['transfer_asset_sha256'].items():
        if sha(root/'assets'/name)!=digest:
            return False
    return skip_empty_disk(scene)


def skip_empty_disk(scene):
    tree=scene.world.node_tree
    def image_name(node):
        return Path(bpy.path.abspath(node.image.filepath,library=node.image.library)).name
    output=next((node for node in tree.nodes if node.type=='OUTPUT_WORLD'),None)
    if output is None:
        return False
    sources=output.inputs['Surface'].links
    if len(sources)!=1 or sources[0].from_node.type!='BACKGROUND':
        return False
    disk_background=sources[0].from_socket
    channels=next((node for node in tree.nodes if node.type=='SEPXYZ'),None)
    if channels is None or not channels.inputs[0].links:
        return False
    transfer=channels.inputs[0].links[0].from_node
    if transfer.type!='TEX_ENVIRONMENT' or image_name(transfer)!='disk-intersections.exr':
        return False
    sky=next((node for node in tree.nodes if node.type=='TEX_ENVIRONMENT' and image_name(node)=='lensed-stars.exr'),None)
    if sky is None:
        return False
    star_background=tree.nodes.new('ShaderNodeBackground')
    tree.links.new(sky.outputs['Color'],star_background.inputs['Color'])
    visibility=tree.nodes.new('ShaderNodeMath');visibility.operation='GREATER_THAN'
    visibility.inputs[1].default_value=0
    tree.links.new(channels.outputs['Z'],visibility.inputs[0])
    branch=tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(visibility.outputs[0],branch.inputs[0])
    tree.links.new(star_background.outputs[0],branch.inputs[1])
    tree.links.new(disk_background,branch.inputs[2])
    tree.links.new(branch.outputs[0],output.inputs['Surface'])
    return True


if __name__=='__main__':
    if prepare(Path(bpy.data.filepath).resolve(),bpy.data.scenes['horizon']):
        print('Using the verified CPU horizon shader.',flush=True)
