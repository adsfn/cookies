"""Blender background build. Pass screenshots 5 and 3 and an output directory after --."""
import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model

STEM = 'peanut-butter-sandwiches'
RADIUS, OFFSET, THICKNESS, FILL = 20, 15, 9, 3
WEB, MASTER = 42, 124
noise = model.noise


def reference(path, size):
    frame = bpy.data.images.load(str(path))
    if tuple(frame.size) != size:
        raise ValueError(f'Expected {size} for {path.name}')
    pixels = np.empty(size[0]*size[1]*4, dtype='f')
    frame.pixels.foreach_get(pixels)
    bpy.data.images.remove(frame)
    linear = pixels.reshape(size[1],size[0],4)[::-1,:,:3]
    return 255*np.where(linear<.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)


def sample(frame,u,v):
    u = np.clip(u,0,frame.shape[1]-1.01)
    v = np.clip(v,0,frame.shape[0]-1.01)
    j,i = u.astype(int),v.astype(int)
    a,b = (u-j)[...,None],(v-i)[...,None]
    return ((1-b)*((1-a)*frame[i,j]+a*frame[i,j+1])
            + b*((1-a)*frame[i+1,j]+a*frame[i+1,j+1]))


def projection(x,y):
    # Undo the diagonal perspective of the whole sandwich in screenshot 5.
    u = 312+2.91*x+3.62*y
    v = 88+2.46*x-2.15*y
    face = sample(overhead,u,v)*[.96,.77,.56]
    radius = np.hypot(x,y)/outline(np.arctan2(y,x))
    weight = np.clip((.95-radius)*7,0,1)*np.clip((v-3)/10,0,1)
    return face,weight


def outline(angle):
    # Radial intersection with the outer arc of each pressed dough ball.
    along = OFFSET*np.sqrt(np.cos(angle)**2+.005)
    return along+np.sqrt(RADIUS**2-OFFSET**2+along**2)


def surface(x,y):
    d = np.hypot(np.sqrt(x*x+1)-OFFSET,y)/RADIUS
    # The second fork press is shallower, leaving the earlier ridges visible.
    a = np.sqrt(x*x+.04)-OFFSET+.27*noise(x,y,7,4)
    b = y+.15*noise(x,y,6,3)
    groove = np.zeros_like(d)
    for k in [-9,-3,3,9]:
        groove += np.exp(-((a-k)/1.26)**2)*np.clip((17-abs(b))/5,0,1)
        groove += .86*np.exp(-((b-k)/1.31)**2)*np.clip((17-abs(a))/5,0,1)
    fine = noise(x,y,.18,1)
    grain = noise(x,y,.54,8)
    coarse = noise(x,y,2.7,9)
    pores = np.clip(grain-1.1,0,1)
    face,weight = projection(x,y)
    relief = np.clip((face[...,1]-148)/60,-1,1)
    edge = np.minimum(d,1)
    z = THICKNESS-.85*edge**2-2.3*edge**9-.55*groove/(.7+groove)+1.27*weight*relief
    z += .19*coarse+.11*grain-.22*pores
    micro = .035*fine+.036*grain
    toast = np.clip(d**4,0,1)
    value = 1+.09*fine+.065*grain+.035*coarse-.32*groove-.22*pores
    colour = np.stack([216-23*toast,160-34*toast,98-31*toast],axis=-1)
    # Wrap a strip of the lower biscuit in screenshot 3 around both exposed rims.
    angle = np.arctan2(y,x)
    t = np.hypot(x,y)/outline(angle)
    sx = 132+50*np.sin(6*angle)
    sy = 224+.32*(sx-132)+np.clip((t-1)*76,0,27)-12
    side = sample(profile,sx,sy)*[1.04,.91,.74]
    blend = np.clip((t-.90)*9,0,1)[...,None]
    base = colour*value[...,None]
    base = (1-blend)*base+blend*(.62*side+.38*colour)*(1+.095*fine[...,None]+.06*grain[...,None])
    colour = base+.87*weight[...,None]*(face*(1+.065*fine[...,None])-base)
    return z,micro,np.clip(colour,15,249)


def biscuit(group, mat, rings, upper):
    shell = model.Shell()
    rng = np.random.default_rng(741 if upper else 964)
    for i in range(rings+1):
        n = max(1,6*i)
        angle = (np.arange(n)+rng.uniform(-.13,.13,n))*model.TAU/n
        r = outline(angle)*i/rings
        r += (i/rings)**6*(.27*np.sin(21*angle)+rng.uniform(-.23,.23,n))
        x,y = r*np.cos(angle),r*np.sin(angle)
        z,micro,_ = surface(x,y)
        if rings == MASTER:
            z += micro
        shell.ring(list(zip(x,y,z)))
    shell.shoulder = len(shell.verts)
    for width,height in [(1.012,.82),(1.023,.58),(1.013,.27),(.994,.09),(.958,0)]:
        w = width+.007*np.sin(34*angle+height*5)
        w += rng.uniform(-.009,.009,n)
        shell.ring(list(zip(x*w,y*w,z*height)))
        spread = 1+.36*(1-height)
        shell.side_uv.extend(zip(x*spread,y*spread))
    shell.ring([(0,0,0)])
    shell.side_uv.append((0,0))
    obj = shell.object('Fork pressed top' if upper else 'Lower biscuit',group,mat,True)
    obj.location.z = (THICKNESS+(FILL if upper else 0))*.001
    if not upper:
        obj.rotation_euler = (np.pi,0,.035)
        obj.location.x = -.00065
    return obj


def build(master,images):
    group = bpy.data.collections.new('Peanut butter sandwich')
    bpy.context.scene.collection.children.link(group)
    dough = model.material('Almond crumb',(1,1,1),.72,images,master)
    cream = model.material('Peanut butter',(.49,.171,.035),.36,master=master)
    rings = MASTER if master else WEB
    top = biscuit(group,dough,rings,True)
    biscuit(group,dough,rings,False)
    filling = model.Shell()
    filling.ring([(0,0,THICKNESS-.2)])
    a = np.arange(rings*3)*model.TAU/(rings*3)
    r = outline(a)*(.963+.027*np.sin(7*a)+.015*np.cos(11*a))
    for w,t in [(.93,-.06),(.99,.06),(1.01,.39),(1,.71),(.974,.94),(.92,1.05)]:
        filling.ring(list(zip(w*r*np.cos(a),w*r*np.sin(a),np.full_like(a,THICKNESS+FILL*t))))
    filling.ring([(0,0,THICKNESS+FILL+.2)])
    filling.object('Peanut butter seam',group,cream)

    def pin(x,y):
        hit,p,_,_ = top.ray_cast((x*.001,y*.001,.04),(0,0,-1))
        if not hit:
            raise ValueError('Pin outside sandwich')
        return [p.x,p.z+top.location.z,-p.y]

    top['centre'] = pin(0,0)
    top['edge'] = [c for t in np.arange(32)*model.TAU/32
                   for c in pin(.93*outline(t)*np.cos(t),.93*outline(t)*np.sin(t))]
    top['chip'] = [c for x in (-18,18) for y in (-9,9) for c in pin(x,y)]


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Use Blender background mode')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model.OUT.mkdir(parents=True,exist_ok=True)
    overhead = reference(Path(sys.argv[-3]),(553,837))
    profile = reference(Path(sys.argv[-2]),(487,410))
    model.bake_maps(surface)
    images = [bpy.data.images.load(str(model.OUT/(name+'.jpg'))) for name in ('crumb','grain')]
    images[1].colorspace_settings.name = 'Non-Color'
    for image in images:
        image.pack()
    build(False,images)
    bpy.ops.export_scene.gltf(filepath=str(model.OUT/(STEM+'.glb')),export_format='GLB',
                              export_normals=False,export_yup=True,export_extras=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    build(True,images)
    bpy.context.scene.view_settings.exposure = -.75
    model.studio(STEM,lens=72,aim_height=.011)
