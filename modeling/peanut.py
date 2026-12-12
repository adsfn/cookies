"""Blender background build. Arguments after -- are screenshots 5, 3 and the output folder."""
from pathlib import Path
import sys
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model

STEM = 'peanut-butter-sandwiches'
THICKNESS, FILL = 10.3, 2.6  # estimated mm
WEB, MASTER = 62, 156
# Trace the two rails of the whole upper sandwich in frame 5, inside the crust.
BACK = [(210,17),(225,12),(241,6),(266,2),(296,2),(317,5),(339,14),
        (356,29),(364,44),(366,57),(381,60),(398,63),(419,73),
        (438,87),(450,100),(460,119),(466,137),(465,152),(460,164),(437,184)]
FRONT = [(210,17),(193,32),(185,40),(174,56),(171,72),(176,87),(188,97),
         (209,104),(230,104),(249,98),(253,103),(245,122),(246,143),
         (257,163),(279,180),(310,190),(344,196),(379,197),(408,194),(423,189),(437,184)]
# Horizontal registration in frame 3, along with the top and bottom of each biscuit.
PROFILE = np.array([
    (50,107,140,173,203),(78,84,151,181,231),(105,86,157,188,244),
    (134,89,166,198,251),(165,105,179,209,261),(185,111,187,216,267),
    (205,133,194,222,269),(223,145,195,235,262),(236,148,190,259,269),
    (253,168,192,259,292),(277,170,211,250,302),(306,177,223,260,326),
    (342,180,239,279,337),(370,193,251,297,350),(398,211,268,312,357),
    (421,230,279,322,350),(430,244,284,329,345)])
ORIGIN = [324,96]
# Two projected axes in pixels/mm. Undo the diagonal view of the parchment.
AXES = np.array([[2.93,2.53],[3.83,-2.25]])


def reference(path, size):
    frame = bpy.data.images.load(str(path))
    if tuple(frame.size) != size:
        raise ValueError(f'Expected {size} for {path.name}')
    pixels = np.empty(frame.size[0]*frame.size[1]*4, dtype='f')
    frame.pixels.foreach_get(pixels)
    bpy.data.images.remove(frame)
    rgb = pixels.reshape(size[1],size[0],4)[::-1,:,:3]
    return np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)


def sample(image,u,v):
    u,v = np.clip(u,0,image.shape[1]-2),np.clip(v,0,image.shape[0]-2)
    i,j = u.astype(int),v.astype(int)
    a,b = (u-i)[...,None],(v-j)[...,None]
    return ((1-b)*((1-a)*image[j,i]+a*image[j,i+1])
            + b*((1-a)*image[j+1,i]+a*image[j+1,i+1]))


def rail(points):
    xy = (np.asarray(points)-ORIGIN) @ np.linalg.inv(AXES)
    return xy[np.argsort(xy[:,0])].T


def coordinates(s,t):
    back,front = rail(BACK),rail(FRONT)
    x = back[0,0]+(back[0,-1]-back[0,0])*s
    lo,hi = np.interp(x,*front),np.interp(x,*back)
    return x,lo+(hi-lo)*t


def colour(x,y):
    return sample(overhead,ORIGIN[0]+2.93*x+3.83*y,ORIGIN[1]+2.53*x-2.25*y)


def texture(name, rgb):
    h,w = rgb.shape[:2]
    image = bpy.data.images.new(name,w,h,alpha=False)
    rgba = np.ones((h,w,4),dtype='f')
    rgba[:,:,:3] = np.clip(rgb,0,1)**2.2
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(model.OUT/(name+'.png'))
    image.file_format = 'PNG'
    image.save()
    bpy.data.images.remove(image)
    result = bpy.data.images.load(str(model.OUT/(name+'.png')))
    result.pack()
    return result


def maps():
    t,s = np.mgrid[0:1:320j,0:1:512j]
    top = texture('Fork impressions',colour(*coordinates(s,t)))
    h,u = np.mgrid[0:1:96j,0:1:768j]
    # Unroll both rims and feather the photographed crown into the side view.
    along = np.minimum(u,1-u)*2
    x,y = coordinates(along,(u>.5).astype(float))
    rim = colour(x,y)
    u = 50+380*along
    bands = [np.interp(u,PROFILE[:,0],col) for col in PROFILE.T[1:]]
    sides = []
    for name,a,b in [('Upper crumb',bands[1],bands[0]),('Lower crumb',bands[2],bands[3])]:
        crumb = sample(profile,u,a+(b-a)*h)*[.88,.81,.74]
        fade = np.clip((h-.61)/.39,0,1)[...,None]
        sides.append(texture(name,crumb*(1-fade)+rim*fade))
    return [top,*sides]


def height(x,y,t,s):
    # Separate local shadows inside the actual fork impressions from the light gradient.
    light = colour(x,y)[...,1]
    local = sum(colour(x+i,y+j)[...,1] for i in (-2,0,2) for j in (-2,0,2))/9
    roll = np.maximum(abs(2*t-1),abs(2*s-1))
    z = THICKNESS-3.3*roll**6-.88*roll**2
    z += np.clip((light-local)*5.5,-1.65,1.3)+1.1*(local-.52)
    return z+.095*model.noise(x,y,.72,2)


def layer(group,mats,n,upper):
    # Graded spacing keeps the vertices at the two tips distinct.
    s = np.linspace(.003,.997,2*n+1)
    t,s = np.meshgrid(np.linspace(0,1,n+1),s,indexing='ij')
    x,y = coordinates(s,t)
    z = height(x,y,t,s)
    scale = 1+.24*(s-.5)
    x,y = (x+4)/scale,y/scale
    shell = model.Shell()
    shell.verts = list(zip(x.ravel(),y.ravel(),z.ravel()))
    grid = np.arange(x.size).reshape(x.shape)
    for row in range(n):
        for col in range(2*n):
            a,b = int(grid[row,col]),int(grid[row+1,col])
            shell.faces.extend([(a,a+1,b),(b,a+1,b+1)])
    top_count = len(shell.faces)
    border = np.r_[grid[0,:-1],grid[:-1,-1],grid[-1,:0:-1],grid[:0:-1,0]]
    shell.last = border.tolist()
    bx,by,bz = [v.ravel()[border] for v in (x,y,z)]
    # Offset along the local edge normal instead of stretching the crumb radially.
    dx,dy = [np.roll(v,-2)-np.roll(v,2) for v in (bx,by)]
    norm = np.maximum(.001,np.hypot(dx,dy))
    u = np.where(t>.5,1-s*.5,s*.5)
    side_uv = list(zip(u.ravel(),np.ones(x.size)))
    for level,width in [(.92,.72),(.73,1.05),(.48,1.2),(.25,1.12),(.09,.54),(0,-.51)]:
        variation = model.noise(bx+by*.4,by+level*7,1.52,7 if upper else 8)
        w = width+.21*variation
        shell.ring(list(zip(bx+dy*w/norm,by-dx*w/norm,bz*level)))
        side_uv.extend(zip(u.ravel()[border],np.full_like(bx,level)))
    shell.ring([(0,0,0)])
    side_uv.append((.5,.5))
    if not upper:
        shell.verts = [(x,y,-z) for x,y,z in shell.verts]
    obj = shell.object('Upper fork press' if upper else 'Lower fork press',group,mats[0])
    mesh = obj.data
    mesh.materials.append(mats[1 if upper else 2])
    mesh.materials.append(mats[3])
    slots = np.ones(len(mesh.polygons),dtype=np.int32)
    slots[:top_count] = 0
    slots[-len(border):] = 2
    mesh.polygons.foreach_set('material_index',slots)
    ids = np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    uv = np.asarray(side_uv,'f')[ids]
    uv[:3*top_count] = np.stack([s.ravel(),t.ravel()],axis=1)[ids[:3*top_count]]
    mesh.uv_layers.new(name='Photographed surfaces').data.foreach_set('uv',uv.ravel())
    mesh.update()
    obj.location.z = (THICKNESS+(FILL if upper else 0))*.001
    if not upper:
        obj.rotation_euler = (0,0,.031)
        obj.location.x = -.0005
    return obj,bx,by


def build(master,images):
    group = bpy.data.collections.new('Peanut butter sandwich')
    bpy.context.scene.collection.children.link(group)
    mats = [model.material(im.name,(1,1,1),.76,[im],master) for im in images]
    for mat in mats:
        mat.node_tree.nodes.get('Principled BSDF').inputs['Coat Weight'].default_value = 0
    mats.append(model.material('Inner crumb',(.39,.16,.063),.74,master=master))
    n = MASTER if master else WEB
    top,x,y = layer(group,mats,n,True)
    layer(group,mats,n if master else 32,False)
    # The filling bulges at the waist and thins towards both outer edges.
    shell = model.Shell()
    shell.ring([(0,0,THICKNESS-.25)])
    x,y = x[::2],y[::2]
    bulge = np.exp(-(x/6)**2)
    r = 1.01+.103*bulge+.024*np.sin(.32*x+y*.17)
    for width,t in [(.92,-.19),(.99,-.03),(1.014,.35),(1,.72),(.982,1.02),(.92,1.19)]:
        z = THICKNESS+FILL*t+.27*np.sin(.42*x+.25*y)
        shell.ring(list(zip(x*r*width,y*r*width,z)))
    shell.ring([(0,0,THICKNESS+FILL+.3)])
    shell.object('Peanut butter',group,model.material('Peanut butter',(.49,.21,.073),.29,master=master))

    def pin(s,t):
        x,y = coordinates(s,t)
        x,y = (x+4)/(1+.24*(s-.5)),y/(1+.24*(s-.5))
        hit,p,_,_ = top.ray_cast((x*.001,y*.001,.04),(0,0,-1))
        if not hit:
            raise ValueError('Guide outside crown')
        return [p.x,p.z+top.location.z,-p.y]

    top['centre'] = pin(.5,.5)
    top['edge'] = [v for s in np.linspace(.06,.94,14) for t in (.05,.95) for v in pin(s,t)]
    top['chip'] = [v for s in (.24,.76) for t in (.35,.65) for v in pin(s,t)]


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Use Blender background mode')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model.OUT.mkdir(parents=True,exist_ok=True)
    overhead = reference(Path(sys.argv[-3]),(553,837))
    profile = reference(Path(sys.argv[-2]),(487,410))
    images = maps()
    build(False,images)
    bpy.ops.export_scene.gltf(filepath=str(model.OUT/(STEM+'.glb')),export_format='GLB',
                              export_normals=False,export_yup=True,export_extras=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    build(True,images)
    bpy.context.scene.view_settings.exposure = -.39
    model.studio(STEM,lens=70,aim_height=.012)
