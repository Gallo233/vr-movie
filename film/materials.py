"""Shared, editable Cycles surfaces and world shaders."""
from pathlib import Path

import bpy

from geometry import animate


ASSETS = Path(__file__).parent / 'assets'


class Graph:
    def __init__(self, tree):
        self.tree = tree
        tree.nodes.clear()

    def node(self, kind, label=None):
        n = self.tree.nodes.new(kind)
        if label:
            n.label = label
        return n

    def put(self, destination, value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,destination)
        else:
            destination.default_value = value

    def math(self, operation, a, b=0):
        n = self.node('ShaderNodeMath')
        n.operation = operation
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def vector(self, op, a, b=None):
        n = self.node('ShaderNodeVectorMath')
        n.operation = op
        self.put(n.inputs[0],a)
        if b is not None:
            self.put(n.inputs['Scale'] if op=='SCALE' else n.inputs[1],b)
        return n.outputs['Value' if op in {'LENGTH','DOT_PRODUCT','DISTANCE'} else 'Vector']

    def ramp(self, fac, stops, label=None):
        n = self.node('ShaderNodeValToRGB',label)
        r = n.color_ramp
        r.elements.remove(r.elements[1])
        for i,(x,color) in enumerate(stops):
            e = r.elements[0] if i==0 else r.elements.new(x)
            e.position = x
            if isinstance(color,(int,float)):
                color = (color,)*3
            e.color = (*color,1)
        self.put(n.inputs[0],fac)
        return n.outputs['Color']

    def noise(self, coord, scale, detail=4, rough=0.6, distortion=0):
        n = self.node('ShaderNodeTexNoise')
        for key,val in [('Vector',coord),('Scale',scale),('Detail',detail),
                        ('Roughness',rough),('Distortion',distortion)]:
            self.put(n.inputs[key],val)
        return n.outputs['Fac']

    def mix(self, factor, a, b):
        n = self.node('ShaderNodeMixShader')
        for i,val in enumerate((factor,a,b)):
            self.put(n.inputs[i],val)
        return n.outputs[0]

    def emission(self,color,strength=1):
        n = self.node('ShaderNodeEmission')
        self.put(n.inputs['Color'],color)
        self.put(n.inputs['Strength'],strength)
        return n.outputs[0]

    def env(self,filename,direction=None,raw=False):
        n = self.node('ShaderNodeTexEnvironment')
        n.image = bpy.data.images.load(str(ASSETS/filename),check_existing=True)
        if raw:
            n.image.colorspace_settings.name = 'Non-Color'
        if direction is not None:
            self.put(n.inputs['Vector'],direction)
        return n.outputs['Color']

    def tile(self, filename, coordinates, raw=False):
        node = self.node('ShaderNodeTexImage',filename)
        node.image = bpy.data.images.load(str(ASSETS/filename),check_existing=True)
        if raw:
            node.image.colorspace_settings.name = 'Non-Color'
        node.projection='BOX'
        node.projection_blend=0.18
        self.put(node.inputs['Vector'],coordinates)
        return node.outputs['Color']

    def finish(self, shader, world=False, volume=False):
        n = self.node('ShaderNodeOutputWorld' if world else 'ShaderNodeOutputMaterial')
        self.put(n.inputs['Volume' if volume else 'Surface'],shader)
        # Lay out nodes by dependency so the saved project is convenient to edit.
        depths = {}
        def visit(node, depth):
            if depths.get(node,-1)>=depth:
                return
            depths[node] = depth
            for socket in node.inputs:
                for link in socket.links:
                    visit(link.from_node,depth+1)
        visit(n,0)
        rows = {}
        for node,depth in depths.items():
            row = rows.get(depth,0)
            node.location = (-230*depth,-330*row)
            rows[depth] = row+1


def material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat,Graph(mat.node_tree)


def pbr(name, rgb, metal, rough, texture=True, foil=False):
    mat,g = material(name)
    mat.diffuse_color = (*rgb,1)
    bs = g.node('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (*rgb,1)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    if texture:
        coord = g.node('ShaderNodeTexCoord').outputs['Generated']
        crystalline = g.noise(coord,13 if foil else 34,3,0.63,0.25)
        g.put(bs.inputs['Roughness'],g.ramp(crystalline,[
            (0.18,max(0.04,rough-0.16)),(0.8,min(0.96,rough+0.16))],'Finish variation'))
        if foil:
            cells=g.node('ShaderNodeTexVoronoi','Fold valleys')
            cells.feature='DISTANCE_TO_EDGE'
            g.put(cells.inputs['Vector'],coord)
            cells.inputs['Scale'].default_value=14
            height=g.math('ADD',g.math('MULTIPLY',crystalline,0.36),cells.outputs['Distance'])
        else:
            height=crystalline
        bump=g.node('ShaderNodeBump','Microstructure')
        bump.inputs['Strength'].default_value=0.37 if foil else 0.14
        bump.inputs['Distance'].default_value=0.035 if foil else 0.008
        g.put(bump.inputs['Height'],height)
        g.put(bs.inputs['Normal'],bump.outputs[0])
    g.finish(bs.outputs[0])
    return mat


def luminous(name,color,strength):
    mat,g=material(name)
    mat.diffuse_color=(*color,1)
    g.finish(g.emission((*color,1),strength))
    return mat


def rolled_plate(name, paint, metal, stock, wear):
    mat,g=material(name)
    mat.diffuse_color=(*paint,1)
    co=g.node('ShaderNodeTexCoord').outputs['Object']
    co=g.vector('SCALE',co,0.48)
    pattern=g.tile(stock+'-Diffuse.jpg',co)
    rough=g.tile(stock+'-Rough.jpg',co,True)
    relief=g.tile(stock+'-Displacement.jpg',co,True)
    luminance=g.node('ShaderNodeRGBToBW')
    g.put(luminance.inputs[0],pattern)
    value=g.ramp(luminance.outputs[0],[(0.005,0.24),(0.055,0.55),(0.26,0.87),(0.78,1.0)])
    base=g.vector('SCALE',paint,value)
    mottling=g.node('ShaderNodeMixRGB','Oxidation under the enamel')
    mottling.inputs[0].default_value=wear
    g.put(mottling.inputs[1],base)
    g.put(mottling.inputs[2],pattern)
    bump=g.node('ShaderNodeBump','Millimetre-scale pitting')
    bump.inputs['Strength'].default_value=0.42
    bump.inputs['Distance'].default_value=0.008
    g.put(bump.inputs['Height'],relief)
    bs=g.node('ShaderNodeBsdfPrincipled')
    g.put(bs.inputs['Base Color'],mottling.outputs[0])
    g.put(bs.inputs['Roughness'],g.ramp(rough,[(0.04,0.20),(0.80,0.61)]))
    g.put(bs.inputs['Normal'],bump.outputs[0])
    bs.inputs['Metallic'].default_value=metal
    g.finish(bs.outputs[0])
    return mat


def frozen_steel():
    mat,g=material('Engine armour · wind-scoured paint, iron and rime')
    geom=g.node('ShaderNodeNewGeometry')
    pos=geom.outputs['Position']
    metal=g.tile('rusty_painted_metal-Diffuse.jpg',g.vector('SCALE',pos,0.048))
    section=g.noise(pos,0.041,4,0.61)
    streaks=g.noise(g.vector('MULTIPLY',pos,(0.20,0.20,0.028)),1,4,0.67)
    normal=g.node('ShaderNodeSeparateXYZ')
    g.put(normal.inputs[0],geom.outputs['Normal'])
    wind=g.math('ADD',g.math('MULTIPLY',normal.outputs['Z'],0.59),
                g.math('ADD',g.math('MULTIPLY',section,0.42),g.math('MULTIPLY',streaks,0.29)))
    frost=g.ramp(wind,[(0.48,0),(0.62,0.045),(0.76,0.51),(0.94,0.90)])
    paint=g.node('ShaderNodeMixRGB')
    paint.inputs[0].default_value=0.22
    paint.inputs[1].default_value=(0.13,0.15,0.16,1)
    g.put(paint.inputs[2],metal)
    colour=g.node('ShaderNodeMixRGB')
    g.put(colour.inputs[0],frost)
    g.put(colour.inputs[1],paint.outputs[0])
    colour.inputs[2].default_value=(0.72,0.79,0.85,1)
    bs=g.node('ShaderNodeBsdfPrincipled')
    g.put(bs.inputs['Base Color'],colour.outputs[0])
    g.put(bs.inputs['Metallic'],g.math('MULTIPLY',0.69,g.math('SUBTRACT',1,frost)))
    g.put(bs.inputs['Roughness'],g.math('ADD',0.37,g.math('MULTIPLY',frost,0.47)))
    bump=g.node('ShaderNodeBump')
    bump.inputs['Distance'].default_value=0.073
    g.put(bump.inputs['Height'],g.math('ADD',section,streaks))
    g.put(bs.inputs['Normal'],bump.outputs[0])
    g.finish(bs.outputs[0])
    return mat


def palette():
    return {
        'frost':frozen_steel(),
        'hull':rolled_plate('Ivory enamel · worn edges',(0.78,0.79,0.74),0.28,'rusty_painted_metal',0.045),
        'silver':rolled_plate('Machined alloy',(0.55,0.59,0.61),0.84,'metal_plate_02',0.12),
        'dark':rolled_plate('Industrial graphite',(0.061,0.079,0.091),0.74,'metal_plate_02',0.05),
        'primer':rolled_plate('Iron oxide primer',(0.38,0.105,0.039),0.38,'rusty_painted_metal',0.31),
        'fabric':pbr('Beta cloth · quilted white',(0.78,0.79,0.75),0.07,0.73,foil=True),
        'carbon':pbr('Carbon · seals',(0.014,0.024,0.031),0.22,0.46),
        'foil':pbr('MLI · creased gold',(0.63,0.31,0.068),0.87,0.29,foil=True),
        'orange':pbr('High visibility · oxide',(0.64,0.169,0.034),0.27,0.38),
        'yellow':pbr('EVA safety rail',(0.70,0.45,0.064),0.33,0.37),
        'solar':pbr('Indium photovoltaic',(0.016,0.045,0.115),0.70,0.24),
        'glass':pbr('Observation glass',(0.018,0.069,0.096),0.71,0.12),
        'stone':pbr('Monolith · polished basalt',(0.011,0.014,0.018),0.56,0.23),
        'cold':luminous('Guide lights · ice',(0.51,0.83,1),3.2),
        'warm':luminous('Cabin lights · amber',(1,0.59,0.23),2.8),
        'white':luminous('Silk-screen markings',(0.84,0.86,0.80),0.78),
        'red':luminous('Navigation red',(1,0.085,0.027),4.5)
    }


def space_world(name):
    world=bpy.data.worlds.new(name)
    world.use_nodes=True
    g=Graph(world.node_tree)
    stars=g.node('ShaderNodeBackground','NASA celestial atlas')
    g.put(stars.inputs['Color'],g.env('star-map.jpg'))
    stars.inputs['Strength'].default_value=0.32 if name=='Outer solar system' else 0.50
    fill=g.node('ShaderNodeBackground','Orbit ambient bounce')
    fill.inputs['Color'].default_value=(0.22,0.28,0.40,1)
    fill.inputs['Strength'].default_value=0.10
    visible=g.node('ShaderNodeLightPath').outputs['Is Camera Ray']
    g.finish(g.mix(visible,fill.outputs[0],stars.outputs[0]),world=True)
    return world


def atmosphere(name, tint):
    mat,g=material(name)
    fresnel=g.node('ShaderNodeFresnel')
    fresnel.inputs['IOR'].default_value=1.052
    fac=g.math('MINIMUM',0.58,g.math('MULTIPLY',fresnel.outputs[0],1.20))
    scatter=g.node('ShaderNodeBsdfDiffuse')
    scatter.inputs['Color'].default_value=(*tint,1)
    g.finish(g.mix(fac,g.node('ShaderNodeBsdfTransparent').outputs[0],scatter.outputs[0]))
    return mat


def ocean_surface():
    mat,g=material('Ocean world · measured land and sea')
    coord=g.node('ShaderNodeTexCoord').outputs['Object']
    direction=g.vector('NORMALIZE',coord)
    ground=g.env('earth-21600.jpg',direction)
    ground=g.vector('ADD',g.vector('MULTIPLY',ground,(0.96,1.01,1.05)),(0.002,0.009,0.022))
    height=g.node('ShaderNodeAttribute','Measured height above sea level')
    height.attribute_name='land elevation in metres'
    rough=g.ramp(g.math('MULTIPLY',height.outputs['Fac'],0.12),[(0,0.40),(0.99,0.75)])
    bs=g.node('ShaderNodeBsdfPrincipled')
    g.put(bs.inputs['Base Color'],ground)
    g.put(bs.inputs['Roughness'],rough)
    bs.inputs['IOR'].default_value=1.335
    g.finish(bs.outputs[0])
    return mat
