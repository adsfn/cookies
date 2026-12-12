"""Blender background arguments after -- are the supplied MOV and output folder."""
from pathlib import Path
import bpy, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model
from peanut import reference, sample, texture

if not bpy.app.background:
    raise RuntimeError('Run in background mode')
out = Path(sys.argv[-1])
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
editor = scene.sequence_editor_create()
movie = editor.strips.new_movie('Chocolate chip',sys.argv[-2],1,1)
scene.render.resolution_x,scene.render.resolution_y = 360,640
scene.render.resolution_percentage = 100
scene.render.filepath = str(out/'frame.png')
scene.view_settings.view_transform='Standard'
scene.frame_set(107)
bpy.ops.render.render(write_still=True)
scene.sequence_editor_clear()
# Whole foreground cookie on the board at 3.53 s. Stay inside the rim.
outline = [(73,482),(76,457),(86,438),(108,421),(128,414),(148,414),
           (172,424),(192,439),(203,456),(207,476),(201,500),(191,519),
           (171,538),(150,547),(131,547),(108,540),(89,527),(78,507)]
chunks = [[(109,476),(114,459),(128,449),(141,450),(144,486),(117,483)],
          [(162,450),(175,451),(196,463),(196,480),(169,489),(162,487)],
          [(128,526),(155,518),(149,534),(132,544)]]
centre = np.array([139,481])
mm = .51
rings = 63
frame = reference(out/'frame.png',(360,640))
angles = np.array(outline)-centre
theta = np.arctan2(-angles[:,1],angles[:,0])
radius = np.linalg.norm(angles,axis=1)


def border(a):
    return np.interp(a,theta,radius,period=np.pi*2)


def chunk_distance(u,v,poly):
    # Signed distances keep the uneven corners of the chopped pieces.
    sides = []
    for (x,y),(xx,yy) in zip(poly,poly[1:]+poly[:1]):
        sides.append(((xx-x)*(v-y)-(yy-y)*(u-x))/np.hypot(xx-x,yy-y))
    return np.minimum.reduce(sides)


def crust():
    # Extend only crust pixels into the UV margin, excluding the board and hands.
    y,x = np.mgrid[-74:74:448j,-74:74:448j]
    scale = np.minimum(1,border(np.arctan2(y,x))/np.maximum(.01,np.hypot(x,y)))
    rgb = sample(frame,139+x*scale,481-y*scale)
    light = np.clip(1.12-.18*x/74+.06*y/74,.94,1.36)
    rgb *= light[...,None]
    rgb += np.random.default_rng(16).normal(0,.026,x.shape)[...,None]
    return texture('Golden crumb',rgb)


shell = model.Shell()
uv = []
for j in range(rings+1):
    r = j/rings
    a = (np.arange(max(1,5*j))+.32*np.sin(j*2.2))*2*np.pi/max(1,5*j)
    x,y = border(a)*r*np.array([np.cos(a),np.sin(a)])
    u,v = 139+x,481-y
    light = sample(frame,u,v)[:,1]
    local = sum(sample(frame,u+i,v+k)[:,1] for i in (-3,0,3) for k in (-3,0,3))/9
    z = 13.3-2.1*r*r-5.8*r**9+1.12*np.exp(-((r-.77)/.115)**2)
    z += 4*(light-local)+1.8*(local-.4)+.36*model.noise(x,y,6,9)
    for poly in chunks:
        d = chunk_distance(u,v,poly)
        z += 2.15*np.clip((d+2)/5,0,1)-.53*np.exp(-((d+2)/2)**2)
    shell.ring(list(zip(mm*x,mm*y,z)))
    uv.extend(zip(.5+x/148,.5+y/148))
for width,height,fold in [(1.014,.78,.98),(1.02,.5,.96),(1,.25,.94),(.96,0,.92)]:
    shell.ring(list(zip(mm*x*width,mm*y*width,z*height)))
    uv.extend(zip(.5+fold*x/148,.5+fold*y/148))
shell.ring([(0,0,0)])
uv.append((.5,.5))
image = crust()
group = bpy.data.collections.new('Chocolate chip cookies')
scene.collection.children.link(group)
obj = shell.object('Cracked crown',group,model.material('Golden crumb',(1,1,1),.71,[image]))
mesh = obj.data
mesh.materials.append(model.material('Dark chocolate',(1,1,1),.32,[image]))
mesh.materials.append(model.material('Toasted foot',(.23,.092,.027),.73))
ids = np.empty(len(mesh.loops),'i')
mesh.loops.foreach_get('vertex_index',ids)
coords = np.array(uv,'f')[ids]
mesh.uv_layers.new(name='Board projection').data.foreach_set('uv',coords.ravel())
x,y = (coords.reshape(-1,3,2).mean(axis=1).T-.5)*148
slots = np.zeros(len(x),'i')
for poly in chunks:
    slots[chunk_distance(139+x,481-y,poly)>0]=1
slots[5*rings*rings:]=0
slots[-5*rings:]=2
mesh.polygons.foreach_set('material_index',slots)
mesh.update()


def pin(x,y):
    hit,p,_,_ = obj.ray_cast((mm*x*.001,mm*y*.001,.04),(0,0,-1))
    assert hit
    return [p.x,p.z,-p.y]


obj['centre'] = pin(0,0)
obj['edge'] = [v for a in np.arange(24)*np.pi/12 for v in pin(59*np.cos(a),59*np.sin(a))]
obj['chip'] = [v for poly in chunks for x,y in [np.mean(poly,axis=0)] for v in pin(x-139,481-y)]
bpy.ops.export_scene.gltf(filepath=str(out/'chocolate-chip-cookies.glb'),export_format='GLB',
                          export_normals=False,export_extras=True,export_yup=True)
