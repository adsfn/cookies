"""Blender 5.3 background build. Pass the photo directory and output folder after --."""
from pathlib import Path
import sys
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model

STEM = 'sweet-potato-brownies'
HALF, HEIGHT = 30, 23  # millimetres
WEB, MASTER = 42, 119
# Chip positions in the overhead reference, relative to a single serving.
CHIPS = [(1465,1265),(1330,1420),(1700,1380),(1845,1350),(1810,1690),(1460,1820)]
CENTRE = (1565,1515)
SPAN = (750,850)


def texture(folder, number, box, name, tint):
    source = bpy.data.images.load(str(folder/f'{number}-Photo-{number}.jpg'))
    w,h = source.size
    pixels = np.empty(w*h*4, dtype='f')
    source.pixels.foreach_get(pixels)
    x,y,x1,y1 = np.rint(np.array(box)*w/2752).astype(int)
    patch = pixels.reshape(h,w,4)[h-y1:h-y,x:x1].copy()
    bpy.data.images.remove(source)
    patch[:,:,:3] *= tint
    image = bpy.data.images.new(name,x1-x,y1-y,alpha=False)
    image.pixels.foreach_set(patch.ravel())
    image.filepath_raw = str(model.OUT/(name+'.jpg'))
    image.file_format = 'JPEG'
    image.save(quality=94)
    bpy.data.images.remove(image)
    result = bpy.data.images.load(str(model.OUT/(name+'.jpg')))
    result.pack()
    return result


def crown(x,y):
    z = HEIGHT + .38*model.noise(x,y,7,4)+.17*model.noise(x,y,1.6,5)
    z -= .78*(np.maximum(abs(x),abs(y))/HALF)**12
    chip = np.zeros_like(x)
    for px,py in CHIPS:
        d = ((CENTRE[0]+x*SPAN[0]/(2*HALF)-px)/73)**2
        d += ((CENTRE[1]-y*SPAN[1]/(2*HALF)-py)/72)**2
        chip = np.maximum(chip,np.exp(-d**3))
        z += 1.35*np.exp(-d**2)-.42*np.exp(-((d-1)/.28)**2)
    return z,chip


def build(images, rings):
    master = rings == MASTER
    group = bpy.data.collections.new('Brownie slice')
    bpy.context.scene.collection.children.link(group)
    shell = model.Shell()
    shell.ring([(0,0,float(crown(np.array(0.),np.array(0.))[0]))])
    for j in range(1,rings+1):
        t = np.arange(8*j)/(2*j)
        u = np.interp(t,[0,1,2,3,4],[1,1,-1,-1,1])
        v = np.interp(t,[0,1,2,3,4],[-1,1,1,-1,-1])
        # Narrow diagonal corner facets and a broken perimeter.
        extent = HALF*j/rings
        r = extent*(1-.04*np.maximum(0,1-10*abs(abs(u)-abs(v))))
        r += (j/rings)**6*.39*model.noise(u*HALF,v*HALF,2,6)
        x,y = u*r,v*r
        z,_ = crown(x,y)
        shell.ring(list(zip(x,y,z)))
    top_faces = len(shell.faces)
    for level in [ .977,.935,*np.linspace(.88,.08,rings//3),.035,0 ]:
        radius = r + np.interp(level,[0,.035,.08,.935,.977,1],[-1.1,.05,.47,.46,.28,0])
        radius += .22*model.noise(t*60,level*HEIGHT,1.3,7)
        shell.ring(list(zip(u*radius,v*radius,z*level)))
    shell.ring([(0,0,0)])
    crust = model.material('Cacao crust',(1,1,1),.63,[images[0]],master)
    if master:
        crust.node_tree.nodes.get('Principled BSDF').inputs['Coat Weight'].default_value = .045
    obj = shell.object('Sweet potato brownie',group,crust)
    mesh = obj.data
    mesh.materials.append(model.material('Dark chocolate',(1,1,1),.29,[images[0]],master))
    mesh.materials.append(model.material('Cut crumb',(1,1,1),.72,[images[1]],master))
    mesh.materials.append(model.material('Base',(.083,.022,.013),.75,master=master))
    ids = np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    xyz = np.asarray(shell.verts)[ids].reshape(-1,3,3)
    centres = xyz.mean(axis=1)
    slots = (crown(*centres[:,:2].T)[1]>.43).astype(np.int32)
    slots[top_faces:] = 2
    slots[-8*rings:] = 3
    mesh.polygons.foreach_set('material_index',slots)
    uv = .5+xyz[:,:,:2]/(2*HALF)
    sides = xyz[top_faces:]
    along = np.where((abs(centres[top_faces:,0])>abs(centres[top_faces:,1]))[:,None],
                     sides[:,:,1],sides[:,:,0])
    uv[top_faces:,:,0] = .5+along/(2.15*HALF)
    uv[top_faces:,:,1] = .03+.93*sides[:,:,2]/HEIGHT
    mesh.uv_layers.new(name='Crust and cut faces').data.foreach_set('uv',uv.astype('f').ravel())
    mesh.update()

    def pin(x,y):
        hit,p,_,_ = obj.ray_cast((x*.001,y*.001,.05),(0,0,-1))
        if not hit:
            raise ValueError('Guide outside brownie')
        return [p.x,p.z,-p.y]

    obj['centre'] = pin(0,0)
    obj['edge'] = [c for a,b in zip(u[::rings//4],v[::rings//4])
                   for c in pin(a*HALF*.92,b*HALF*.92)]
    obj['chip'] = [c for a,b in CHIPS for c in pin((a-CENTRE[0])*2*HALF/SPAN[0],
                                                 (CENTRE[1]-b)*2*HALF/SPAN[1])]
    flakes = model.Shell()
    rng = np.random.default_rng(36)
    for x,y in rng.uniform(-26,26,(18,2)):
        z = pin(x,y)[1]*1000
        a = np.arange(5)*np.pi*.4+rng.random()*6
        width = rng.uniform(.34,.79)
        flakes.last = []
        flakes.ring([(x,y,z-.8)])
        for s,h in [(1,-.08),(.94,.16),(.69,.32)]:
            flakes.ring(list(zip(x+width*s*np.cos(a),y+.7*width*s*np.sin(a),z+h+.14*np.sin(a))))
        flakes.ring([(x,y,z+.33)])
    flakes.object('Sea salt',group,model.material('Salt',(.83,.79,.76),.34,master=master))


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Use background mode')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = Path(sys.argv[-2])
    model.OUT.mkdir(parents=True,exist_ok=True)
    images = [texture(folder,4,(1190,1090,1940,1940),'Cacao',(.59,.57,.58)),
              texture(folder,3,(1150,1260,1840,1535),'Crumb',(.34,.36,.41))]
    build(images,WEB)
    bpy.ops.export_scene.gltf(filepath=str(model.WEB/(STEM+'.glb')),export_format='GLB',
                              export_extras=True,export_normals=False,export_yup=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    build(images,MASTER)
    bpy.context.scene.view_settings.exposure = -.65
    model.studio(STEM,lens=69,aim_height=.011)
