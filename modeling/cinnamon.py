"""Blender background arguments after --: frames 1, 4, 5, 6 and output folder."""
import sys
from pathlib import Path
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model
from peanut import reference, sample, texture

STEM = 'cinnamon-bites'
SEED = 414
# Radius and height in estimated mm, following the silhouette on the plate.
PROFILE = [(0,0),(10,0),(16,.2),(19,1),(21,3),(23,7),(24,12),
           (23.8,17),(22.7,21),(20,25),(16,28),(11,30),(6,31),(0,31.4)]


def atlas():
    base, plate, hand, crown = [reference(Path(p),size) for p,size in zip(
        sys.argv[-5:-1], [(396,470),(372,303),(530,595),(441,577)])]
    v,u = np.mgrid[0:1:512j,0:1:1024j]
    angle = u*model.TAU
    radius = np.interp(v*13,np.arange(14),np.array(PROFILE)[:,0])
    x,y = radius*np.cos(angle),radius*np.sin(angle)
    # Stay inside the finger-free region and blend before the shoulder.
    top = sample(crown,193+2.88*x,183-2.54*y)
    bottom = sample(base,322+2.18*x,293-2.15*y)
    h = np.clip((v*13-3)/6,0,1)
    along = np.sin(angle*2+.5)
    front = sample(plate,189+37*along,212-40*h)
    # The bite in the hand is tilted diagonally.
    side = sample(hand,248+29*along-38*(h-.5),179-32*along-34*(h-.5))

    def blend(a,b,t):
        t = np.clip(t,0,1)[...,None]
        return a+(b-a)*t*t*(3-2*t)

    band = blend(front,side,.5+.48*np.sin(angle*3))
    rgb = blend(bottom,band,(v*13-2)/2.5)
    rgb = blend(rgb,top,(v*13-7)/2.7)
    grain = np.random.default_rng(SEED).normal(0,.044,v.shape)
    return texture('Cinnamon sugar',rgb+grain[...,None]*np.minimum(radius[...,None]/3,1))


def build(master, image):
    group = bpy.data.collections.new('Cinnamon bite')
    bpy.context.scene.collection.children.link(group)
    shell = model.Shell()
    n,steps = (240,130) if master else (112,52)
    a = np.arange(n)*model.TAU/n
    uv = []
    for j in range(steps+1):
        t = j/steps
        r,z = [np.interp(t*13,np.arange(len(col)),col) for col in zip(*PROFILE)]
        if j in (0,steps):
            shell.ring([(0,0,z)])
            uv.append((.5,t))
            continue
        x,y = np.cos(a),np.sin(a)
        rough = model.noise(r*x+z,r*y-z,.76,SEED)
        bulge = .029*np.sin(3*a+t)+.017*np.cos(5*a+2*t)+.01*np.sin(8*a)
        rad = r*(1+bulge+.008*rough)
        rise = z+np.clip(z/4,0,1)*r/24*(.64*np.sin(2*a+.5)+.38*np.cos(5*a)+.18*rough)
        shell.ring(list(zip(rad*x,rad*y*.955,rise)))
        uv.extend(zip(a/model.TAU,np.full(n,t)))
    mat = model.material('Toasted crust',(1,1,1),.78,[image],master)
    mat.node_tree.nodes.get('Principled BSDF').inputs['Coat Weight'].default_value = 0
    obj = shell.object('Yogurt dough',group,mat)
    mesh = obj.data
    ids = np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    coords = np.array(uv,dtype='f')[ids].reshape(-1,3,2)
    u = coords[:,:,0]
    u[(np.ptp(u,axis=1)>.5)[:,None] & (u<.5)] += 1
    pole = (coords[:,:,1]==0)|(coords[:,:,1]==1)
    u[pole] = ((u.sum(axis=1,keepdims=True)-u)/2)[pole]
    mesh.uv_layers.new(name='Wrapped crust').data.foreach_set('uv',coords.ravel())
    mesh.update()

    def point(radius,angle):
        hit,p,normal,_ = obj.ray_cast((radius*np.cos(angle)*.001,radius*np.sin(angle)*.001,.05),(0,0,-1))
        assert hit
        return p,normal

    for key,r,count in [('centre',0,1),('edge',21,24),('chip',12,16)]:
        obj[key] = [v for a in np.arange(count)*model.TAU/count
                    for p,_ in [point(r,a)] for v in (p.x,p.z,-p.y)]

    rng = np.random.default_rng(SEED)
    sugar = model.Shell()
    for _ in range(4200 if master else 850):
        p,normal = point(21.8*np.sqrt(rng.random()),rng.random()*model.TAU)
        size = rng.uniform(.085,.23)
        rotation = normal.to_track_quat('Z','Y').to_matrix()
        start = len(sugar.verts)
        phase = rng.uniform(0,model.TAU)
        for k in range(4):
            a = phase+k*np.pi/2
            sugar.verts.append(tuple(1000*p+rotation @ model.Vector((size*np.cos(a),size*np.sin(a),-.025))))
        sugar.verts.append(tuple(1000*p+normal*size*.91))
        sugar.faces.extend((start+k,start+(k+1)%4,start+4) for k in range(4))
    sugar.object('Sugar crystals',group,model.material('Sugar',(.92,.73,.52),.26,master=master))


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Run in background mode')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model.OUT.mkdir(parents=True,exist_ok=True)
    image = atlas()
    build(False,image)
    bpy.ops.export_scene.gltf(filepath=str(model.OUT/(STEM+'.glb')),export_format='GLB',
                              export_normals=False,export_yup=True,export_extras=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    build(True,image)
    bpy.context.scene.view_settings.exposure = -.58
    model.studio(STEM,lens=98,aim_height=.015)
