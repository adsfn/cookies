"""Run with blender --background --factory-startup --python modeling/banana.py -- OUTPUT_DIR."""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

RADIUS = 42.5  # mm
HEIGHT = 18.0
SEED = 431
MASTER_RINGS = 206
WEB_RINGS = 55
MAP_SIZE = 768
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[-1]).resolve()
WEB = ROOT / "assets"
# Position on the crown, exposed radius (mm), peak height (mm), shape.
CHIPS = [
    (-.28, .54, 5.1, 3.6, "tip"), (-.60, .06, 5.2, 3.9, "pool"),
    (.12, .37, 4.2, 1.5, "chunk"), (.33, .10, 4.8, 2.3, "pool"),
    (.36, -.22, 4.6, 3.1, "tip"), (-.10, .04, 3.7, 1.3, "chunk"),
    (-.41, -.29, 4.2, 1.8, "chunk"), (.53, .39, 3.7, 1.6, "tip"),
    (.04, -.57, 4.1, 1.3, "pool"), (-.72, .32, 3.2, 1.0, "chunk"),
]
rng = np.random.default_rng(SEED)
FIELD = rng.standard_normal((512, 512)).astype(np.float32)
TAU = math.tau


def noise(x, y, size, seed):
    """Interpolated value noise, with wavelength in millimetres."""
    u, v = x / size + seed * 17.4, y / size + seed * 5.3
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    a, b = u - i, v - j
    a, b = a*a*(3-2*a), b*b*(3-2*b)
    row0 = FIELD[j % 512, i % 512]*(1-a) + FIELD[j % 512, (i+1) % 512]*a
    row1 = FIELD[(j+1) % 512, i % 512]*(1-a) + FIELD[(j+1) % 512, (i+1) % 512]*a
    return row0*(1-b) + row1*b


def outline(angle):
    return RADIUS * (1 + .026*np.sin(3*angle) + .022*np.sin(5*angle+1)
                     + .014*np.cos(8*angle) + .009*np.sin(17*angle)
                     + .005*np.cos(29*angle+2) + .004*np.sin(47*angle))


def surface(x, y):
    radius = np.hypot(x, y) / outline(np.arctan2(y, x))
    # Warped cellular boundaries form a connected network of branching fissures.
    u = x + 2.5*noise(x,y,8,1) + .65*noise(x,y,2,3)
    v = y + 2.1*noise(x,y,7,4) + .7*noise(x,y,2,5)
    i, j = np.floor(u/15).astype(int), np.floor(v/15).astype(int)
    first = second = np.full_like(radius, 1e4)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            a, b = i+dx, j+dy
            px = (a+.5+.36*np.sin(7*a+35*b+2))*15
            py = (b+.5+.37*np.cos(41*a+12*b))*15
            distance = (u-px)**2 + (v-py)**2
            second = np.minimum(second, np.maximum(first, distance))
            first = np.minimum(first, distance)
    gap = np.sqrt(second)-np.sqrt(first)
    roll = radius+.027*noise(x,y,5,8)
    seam = np.exp(-gap/1.6)*np.clip(.76+.57*noise(x,y,9,9), .1, 1.35)
    seam += .61*np.exp(-((roll-.765)/.039)**2)*np.clip(.8+noise(x,y,12,13),0,1.2)
    crown = np.clip((.98-radius)*5, 0, 1)
    grains = noise(x,y,.66,6)
    fine = noise(x,y,.17,7)
    relief = 1.05*noise(x,y,5,10)+.58*noise(x,y,1.9,11)+.32*grains
    height = HEIGHT - 5.3*radius**2 - 3.2*radius**8
    height += (relief-2.05*seam)*(.24+.76*crown)
    height += 1.0*np.exp(-((roll-.855)/.069)**2)
    shadow = np.zeros_like(radius)
    for cx, cy, size, peak, kind in CHIPS:
        d = np.hypot(x-cx*RADIUS, y-cy*RADIUS)/size
        height += .68*np.exp(-((d-1.06)/.29)**2) - 1.45*np.exp(-(d/.83)**4)
        shadow += np.exp(-(d/1.08)**4)
    pores = np.maximum(0, fine-1.15)
    micro = .048*fine+.047*grains-.12*pores
    toast = np.clip((radius-.74)*3.4,0,1)
    light = .92+.105*grains+.16*fine+.088*relief-.22*seam-.46*shadow-.25*pores
    light += .075*noise(x,y,1.2,14)
    # Caramelised flakes and tiny pale almond grains break up the crumb.
    flakes = np.clip(noise(x,y,1.6,18)-.62,0,1)
    flecks = np.clip(noise(x,y,.24,19)-1.3,0,1)
    gold = np.stack([184-9*toast+27*flakes, 137-43*toast-9*flakes,
                     72-37*toast-32*flakes], axis=-1)
    gold += flecks[...,None]*62
    return height, micro, np.clip(gold*light[...,None], 12, 250)


def bake_maps(profile=surface):
    axis = np.linspace(-56,56,MAP_SIZE,dtype=np.float32)
    x, y = np.meshgrid(axis,axis)
    height, micro, colour = profile(x,y)
    # Approximate the skylight occluded by nearby ridges at two scales.
    occlusion = np.zeros_like(height)
    for step in (7, 24):
        for row, col in ((0,step),(0,-step),(step,0),(-step,0)):
            above = np.roll(height,(row,col),axis=(0,1))-height
            occlusion += np.clip(above/(step*112/MAP_SIZE),0,1)
    colour *= np.exp(-.105*occlusion[...,None])
    dy, dx = np.gradient(micro+.12*height,axis[1]-axis[0])
    normal = np.stack([-dx,-dy,np.ones_like(dx)],axis=-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    images = []
    for name, pixels in [('crumb',colour/255), ('grain',normal*.5+.5)]:
        image = bpy.data.images.new(name,MAP_SIZE,MAP_SIZE,alpha=False)
        image.colorspace_settings.name = 'Non-Color' if name=='grain' else 'sRGB'
        rgba = np.ones((MAP_SIZE,MAP_SIZE,4),dtype=np.float32)
        rgba[:,:,:3] = pixels
        image.pixels.foreach_set(rgba.ravel())
        image.file_format = 'JPEG'
        image.filepath_raw = str(OUT / (name+'.jpg'))
        image.save(quality=86)
        images.append(image)
    return images


def material(name, colour, rough, images=None, master=False):
    mat = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0):
        mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    shader = nodes.get("Principled BSDF")
    shader.inputs['Base Color'].default_value = (*colour,1)
    shader.inputs['Roughness'].default_value = rough
    shader.inputs['IOR'].default_value = 1.54 if name=='Salt' else 1.46
    if name=='Salt' and master:
        shader.inputs['Transmission Weight'].default_value = .38
    if images:
        # A thin butter sheen catches the key on high points.
        shader.inputs['Coat Weight'].default_value = .18 if master else 0
        shader.inputs['Coat Roughness'].default_value = .24
        for index, image in enumerate(images):
            tex = nodes.new('ShaderNodeTexImage')
            tex.image = image
            tex.location = (-780,350-index*360)
            if index:
                normal = nodes.new('ShaderNodeNormalMap')
                normal.location = (-430,-50)
                normal.inputs['Strength'].default_value = .72
                link(tex.outputs['Color'],normal.inputs['Color'])
                link(normal.outputs['Normal'],shader.inputs['Normal'])
            else:
                link(tex.outputs['Color'],shader.inputs['Base Color'])
    if master:
        grain = nodes.new('ShaderNodeTexNoise')
        grain.location = (-780,-440)
        grain.inputs['Scale'].default_value = 165 if images else 38
        grain.inputs['Detail'].default_value = 3
        remap = nodes.new('ShaderNodeMapRange')
        remap.location = (-390,-360)
        remap.inputs['To Min'].default_value = rough-.12
        remap.inputs['To Max'].default_value = rough+.12
        link(grain.outputs['Fac'],remap.inputs['Value'])
        link(remap.outputs[0],shader.inputs['Roughness'])
        bump = nodes.new('ShaderNodeBump')
        bump.location = (-120,-500)
        bump.inputs['Distance'].default_value = .00011 if images else .000024
        link(grain.outputs['Fac'],bump.inputs['Height'])
        if images and len(images)>1:
            link(normal.outputs['Normal'],bump.inputs['Normal'])
        link(bump.outputs[0],shader.inputs['Normal'])
    return mat


class Shell:
    """Stitch polygonal contour rings, allowing different vertex counts."""
    def __init__(self):
        self.verts, self.faces, self.last = [], [], []
        self.shoulder = None
        self.side_uv = []

    def ring(self, points):
        prev = self.last
        self.last = list(range(len(self.verts),len(self.verts)+len(points)))
        self.verts.extend(points)
        if not prev:
            return
        a,b = len(prev),len(points)
        i = j = 0
        while i<a or j<b:
            p, q = prev[i%a], self.last[j%b]
            if (i+1)*b <= (j+1)*a:
                if a>1:
                    self.faces.append((p,prev[(i+1)%a],q))
                i += 1
            else:
                if b>1:
                    self.faces.append((p,self.last[(j+1)%b],q))
                j += 1

    def object(self, name, collection, mat, uv=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(np.asarray(self.verts)*.001,[],self.faces)
        mesh.update()
        obj = bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        mesh.materials.append(mat)
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        if uv:
            layer = mesh.uv_layers.new(name='Crust')
            indices = np.empty(len(mesh.loops),dtype=np.int32)
            mesh.loops.foreach_get('vertex_index',indices)
            positions = np.asarray(self.verts)
            xy = positions[:,:2]
            # Unroll the side wall into the unused margin of the top texture.
            if self.shoulder is not None:
                xy = xy.copy()
                xy[self.shoulder:] = np.asarray(self.side_uv)
            coords = xy[indices]/112+.5
            layer.data.foreach_set('uv',coords.astype(np.float32).ravel())
        obj.modifiers.new("Crisp facets",'WEIGHTED_NORMAL').keep_sharp = True
        return obj


def dough(rings,master):
    shell = Shell()
    randoms = np.random.default_rng(SEED)
    for k in range(rings+1):
        count = max(1,round(5.6*k))
        angle = np.arange(count)*TAU/count
        angle += randoms.uniform(-.24,.24,count)*TAU/count
        r = k/rings
        if 0<k<rings:
            r += randoms.uniform(-.24,.24,count)/rings
        distance = r*outline(angle)
        x,y = distance*np.cos(angle),distance*np.sin(angle)
        z,micro,_ = surface(x,y)
        if master:
            z += micro
        shell.ring(list(zip(x,y,z)))
    shell.shoulder = len(shell.verts)
    for factor,level in [(1.018,.84),(1.028,.61),(1.023,.36),(1.006,.18),(.973,.065),(.93,0)]:
        jitter = .009*np.sin(29*angle+level*4)+.004*np.sin(63*angle+level*5)
        shell.ring(list(zip(x*(factor+jitter),y*(factor+jitter),z*level)))
        spread = 1+.21*(1-level)
        shell.side_uv.extend(zip(x*spread,y*spread))
    shell.side_uv.append((0,0))
    shell.ring([(0,0,0)])
    return shell

def top(x,y):
    return float(surface(np.asarray(x),np.asarray(y))[0])


def pieces(collections, materials):
    rand = random.Random(SEED)
    chocolate, salt = Shell(), Shell()
    pins = []
    for j,(cx,cy,size,peak,kind) in enumerate(CHIPS):
        cx,cy = cx*RADIUS,cy*RADIUS
        base = top(cx,cy)+.45
        pins.append([cx,cy,base+peak])
        chocolate.last=[]
        chocolate.ring([(cx,cy,base-4)])
        count = 21 if kind=='pool' else 14
        angles = [(i+rand.uniform(-.16,.16))*TAU/count for i in range(count)]
        radii = [size*rand.uniform(.75,1.22) for _ in angles]
        for width,h in [(.88,-2.6),(1.11,-.65),(1.04,.35*peak),(.94,.74*peak),(.61,.95*peak)]:
            vertices = []
            for a,r in zip(angles,radii):
                offset = max(h,0)/peak
                taper = 1-.6*offset if kind=='tip' else 1
                if kind=='pool':
                    taper *= 1+.19*math.cos(3*a+j)
                x = cx+width*r*math.cos(a)*taper+offset*size*.21
                y = cy+width*r*math.sin(a)*taper*.84
                z = base+h+.29*math.cos(2*a+j)+.12*(x-cx)
                if kind=='pool':
                    z += .45*math.sin(3*a+j)-.23*max(h,0)
                vertices.append((x,y,z))
            chocolate.ring(vertices)
        chocolate.ring([(cx+.29*size,cy,base+peak*(1.38 if kind=='tip' else .91))])
    chocolate.object('Melted chocolate',collections[1],materials[1])
    for _ in range(30):
        a = rand.uniform(0,TAU)
        r = math.sqrt(rand.random())*RADIUS*.86
        x,y = r*math.cos(a),r*math.sin(a)
        if any(math.hypot(x-cx*RADIUS,y-cy*RADIUS)<size for cx,cy,size,*_ in CHIPS):
            continue
        z = top(x,y)
        w = rand.uniform(.34,.97)
        salt.last=[]
        salt.ring([(x,y,z-w-1.15)])
        for f,h in [(.9,-.25),(1,.28),(.76,.64)]:
            corners=[]
            for u,v in [(-1,-.55),(-.72,-.8),(.8,-.66),(1,-.44),(.87,.55),(.55,.76),(-.9,.58)]:
                corners.append((x+f*w*(u*math.cos(a)-v*math.sin(a)),
                                y+f*w*(u*math.sin(a)+v*math.cos(a)), z+w*(h+.34*u)))
            salt.ring(corners)
        salt.ring([(x,y,z+.7*w)])
    salt.object('Flaked salt',collections[2],materials[2])
    return pins


def build(master,images):
    groups=[]
    for label in ['Baked dough','Chocolate','Sea salt']:
        group=bpy.data.collections.new(label)
        bpy.context.scene.collection.children.link(group)
        groups.append(group)
    mats=[material('Almond crumb',(1,1,1),.55,images,master),
          material('Chocolate',(.062,.014,.009),.305,master=master),
          material('Salt',(.84,.79,.71),.34,master=master)]
    shell=dough(MASTER_RINGS if master else WEB_RINGS,master)
    body=shell.object('Brown Butter Banana Cookie',groups[0],mats[0],True)
    pins=pieces(groups,mats)
    if not master:
        def local(p):
            x,y,z=p
            return [x*.001,z*.001,-y*.001]
        rim=[]
        for angle in np.arange(32)*TAU/32:
            x,y=RADIUS*.89*math.cos(angle),RADIUS*.89*math.sin(angle)
            rim.extend(local((x,y,top(x,y))))
        body['edge']=rim
        body['centre']=local((0,0,top(0,0)))
        body['chip']=[n for pin in pins for n in local(pin)]
        bpy.ops.export_scene.gltf(filepath=str(OUT/'procedural-banana.glb'),export_format='GLB',
                                 export_normals=False,export_extras=True,export_yup=True,
                                 export_image_format='AUTO',export_cameras=False,export_lights=False)
    print('Body triangles:', len(shell.faces), flush=True)


def studio(stem='banana-bread', lens=63, aim_height=.009):
    scene=bpy.context.scene
    bpy.context.preferences.filepaths.save_version = 0
    scene.render.engine='CYCLES'
    scene.cycles.samples=24
    scene.cycles.use_denoising=True
    scene.render.resolution_x=900
    scene.render.resolution_y=800
    scene.render.resolution_percentage=100
    scene.world=bpy.data.worlds.new('Warm grey')
    scene.world.color=(.22,.20,.18)
    scene.render.film_transparent=True
    scene.unit_settings.length_unit='MILLIMETERS'
    rig=bpy.data.collections.new('Three-point studio')
    scene.collection.children.link(rig)
    def aim(data,position):
        obj=bpy.data.objects.new(data.name,data)
        rig.objects.link(obj)
        obj.location=position
        obj.rotation_euler=(Vector((0,0,aim_height))-obj.location).to_track_quat('-Z','Y').to_euler()
        return obj
    camera=bpy.data.cameras.new('Product camera')
    camera.lens=lens
    camera.clip_start=.001
    scene.camera=aim(camera,(.012,-.105,.161))
    for name,position,power,size,colour in [
        ('Key',(-.09,-.08,.14),.51,.052,(1,.90,.78)),
        ('Fill',(.105,-.06,.08),.115,.115,(.87,.93,1)),
        ('Rim',(.01,.13,.10),.31,.055,(1,.91,.8))]:
        light=bpy.data.lights.new(name,'AREA')
        light.energy=power
        light.size=size
        light.color=colour
        aim(light,position)
    scene.render.filepath=str(OUT/(stem+'.png'))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')))
    bpy.ops.render.render(write_still=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Run this generator in a separate Blender background process.")
    OUT.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    images=bake_maps()
    build(False,images)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    images=[bpy.data.images.load(str(OUT/(name+'.jpg'))) for name in ('crumb','grain')]
    images[1].colorspace_settings.name='Non-Color'
    for image in images:
        image.pack()
    build(True,images)
    studio()


if __name__=='__main__':
    main()
