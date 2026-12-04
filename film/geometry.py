"""Local-space engineering primitives. Repeated parts share their finished meshes."""
import math
from functools import lru_cache

import bmesh
import bpy
from mathutils import Vector


TAU = math.tau
RAD = math.radians


def mesh_data(name, vertices, faces, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


@lru_cache(maxsize=None)
def box_data(dim, bevel):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        for i in range(3):
            v.co[i] *= dim[i]
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(dim)*0.42),
                        segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new('Milled section')
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = max(abs(c) for c in p.normal) < 0.999
    return mesh


@lru_cache(maxsize=None)
def lathe_data(profile, segments):
    verts, faces = [], []
    for r, z in profile:
        for i in range(segments):
            t = TAU * i / segments
            verts.append((r*math.cos(t), r*math.sin(t), z))
    for row in range(len(profile)-1):
        for i in range(segments):
            j = (i+1) % segments
            a, b = row*segments, (row+1)*segments
            faces.append((a+i,a+j,b+j,b+i))
    faces.append(tuple(range(segments-1,-1,-1)))
    top = (len(profile)-1)*segments
    faces.append(tuple(top+i for i in range(segments)))
    mesh = mesh_data('Turned section', verts, faces, smooth=True)
    mesh.polygons[-1].use_smooth = mesh.polygons[-2].use_smooth = False
    return mesh


@lru_cache(maxsize=None)
def torus_data(radius, tube, seg, sides):
    verts, faces = [], []
    for i in range(seg):
        a = TAU*i/seg
        for j in range(sides):
            b = TAU*j/sides
            r = radius+tube*math.cos(b)
            verts.append((r*math.cos(a), r*math.sin(a), tube*math.sin(b)))
            n, m = (i+1)%seg, (j+1)%sides
            faces.append((i*sides+j,n*sides+j,n*sides+m,i*sides+m))
    return mesh_data('Rolled ring',verts,faces,smooth=True)


@lru_cache(maxsize=None)
def sphere_data(segments, rings):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    mesh = bpy.data.meshes.new('Sphere')
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
    return mesh


class Set:
    def __init__(self, collection):
        self.collection = collection

    def obj(self, name, data, material=None, pos=(0,0,0), parent=None, rot=None):
        obj = bpy.data.objects.new(name, data)
        self.collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        obj.location = pos
        if rot is not None:
            obj.rotation_euler = rot
        if material is not None:
            if not data.materials:
                data.materials.append(material)
            obj.material_slots[0].link = 'OBJECT'
            obj.material_slots[0].material = material
        return obj

    def group(self, name, pos=(0,0,0), parent=None, rot=None):
        obj = self.obj(name,None,pos=pos,parent=parent,rot=rot)
        obj.empty_display_size = 0.3
        return obj

    def box(self, name, pos, dim, mat, bevel=0.04, parent=None, rot=None):
        return self.obj(name,box_data(tuple(dim),bevel),mat,pos,parent,rot)

    def turning(self, name, pos, profile, mat, parent=None, rot=None, seg=96):
        return self.obj(name,lathe_data(tuple(profile),seg),mat,pos,parent,rot)

    def tube(self, name, pos, radius, depth, mat, parent=None, rot=None, seg=36):
        mesh = lathe_data(((1,-0.5),(1,0.5)),seg)
        obj = self.obj(name,mesh,mat,pos,parent,rot)
        obj.scale = (radius,radius,depth)
        return obj

    def bar(self, name, a, b, radius, mat, parent=None, seg=12):
        a, b = Vector(a), Vector(b)
        axis = b-a
        obj = self.tube(name,(a+b)*0.5,radius,axis.length,mat,parent,seg=seg)
        obj.rotation_euler = axis.to_track_quat('Z','Y').to_euler()
        return obj

    def ring(self, name, pos, radius, tube, mat, parent=None, seg=120, sides=12, rot=None):
        return self.obj(name,torus_data(radius,tube,seg,sides),mat,pos,parent,rot)

    def ball(self, name, pos, scales, mat, parent=None, seg=64, rings=32):
        obj = self.obj(name,sphere_data(seg,rings),mat,pos,parent)
        obj.scale = scales
        return obj

    def label(self, text, pos, size, mat, parent=None, rot=None):
        curve = bpy.data.curves.new('Hull marking','FONT')
        curve.body, curve.size = text,size
        curve.align_x, curve.align_y = 'CENTER','CENTER'
        curve.space_character = 1.14
        curve.resolution_u = 6
        return self.obj('Mark · '+text,curve,mat,pos,parent,rot)


def animate(owner, prop, keys, linear=False):
    """Times are seconds on the master. Blender frame 1 is time zero."""
    for t, value in keys:
        setattr(owner,prop,value)
        owner.keyframe_insert(data_path=prop, frame=1+round(t*90,5))
    animation = owner.id_data.animation_data
    path = owner.path_from_id(prop)
    for layer in animation.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(animation.action_slot)
            if not bag:
                continue
            for curve in bag.fcurves:
                if curve.data_path == path:
                    for point in curve.keyframe_points:
                        point.interpolation = 'LINEAR' if linear else 'BEZIER'
                        if not linear:
                            point.handle_left_type = point.handle_right_type = 'AUTO_CLAMPED'


def orbit_xy(radius, angle, z=0):
    return (radius*math.cos(angle),radius*math.sin(angle),z)


def key_light(stage, name, direction, power, color, angle=1):
    data = bpy.data.lights.new(name,'SUN')
    data.energy, data.color, data.angle = power,color,RAD(angle)
    obj = stage.obj(name,data)
    obj.rotation_euler = Vector(direction).to_track_quat('-Z','Y').to_euler()
    return obj


def area_light(stage, name, position, aim, power, color, size):
    data = bpy.data.lights.new(name,'AREA')
    data.energy, data.color, data.shape, data.size = power,color,'DISK',size
    obj = stage.obj(name,data,pos=position)
    obj.rotation_euler = (Vector(aim)-Vector(position)).to_track_quat('-Z','Y').to_euler()
    return obj
