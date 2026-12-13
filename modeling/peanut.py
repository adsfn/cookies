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
WEB, MASTER = 78, 156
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
    # Round the traced corners, particularly the narrow join between lobes.
    for _ in range(4):
        left,right = xy[:-1],xy[1:]
        xy = np.vstack([xy[0],np.stack([.75*left+.25*right,.25*left+.75*right],axis=1).reshape(-1,2),xy[-1]])
    return xy.T


BACK_RAIL, FRONT_RAIL = rail(BACK), rail(FRONT)


def coordinates(s,t):
    back,front = BACK_RAIL,FRONT_RAIL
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
    # A planar map keeps the fork grooves straight across the waist.
    y,x = np.mgrid[-26:26:416j,-40:40:640j]
    X = np.clip(x,*BACK_RAIL[0,[0,-1]])
    Y = np.clip(y,np.interp(X,*FRONT_RAIL),np.interp(X,*BACK_RAIL))
    top = texture('Fork impressions',colour(X,Y)+.039*model.noise(x,y,.19,42)[...,None])
    h,u = np.mgrid[0:1:96j,0:1:1536j]
    # Tile only clean crumb from the profile, avoiding fingers and the gap at
    # the neck. Stagger the two layers and blend the ends of each strip.
    along = u
    # Match the top colour along the same arc-length parameter as the mesh.
    s = .5-.496*np.cos(np.linspace(0,np.pi,501))
    s,t = np.r_[s,s[::-1]],np.repeat([0.,1.],len(s))
    x,y = coordinates(s,t)
    scale = 1+.24*(s-.5)
    X,Y = (x+4)/scale,y/scale
    distance = np.r_[0,np.cumsum(np.hypot(np.diff(X),np.diff(Y)))]
    rim = colour(np.interp(along,distance/distance[-1],x),np.interp(along,distance/distance[-1],y))
    u = 65+353*along
    bands = [np.interp(u,PROFILE[:,0],col) for col in PROFILE.T[1:]]
    sides = []
    for name,a,b in [('Upper crumb',bands[1],bands[0]),('Lower crumb',bands[2],bands[3])]:
        strip = sample(profile,u,a+(b-a)*(.13+.68*h))
        phase = along*5+(.0 if name=='Upper crumb' else .38)
        v = np.clip(h+.043*np.sin(phase*9),0,1)*95
        left = sample(strip, (phase%1)*490,v)
        right = sample(strip, 955+((phase+.5)%1)*520,v)
        blend = np.sin(np.pi*phase)[...,None]**2
        crumb = left*blend+right*(1-blend)
        crumb *= np.mean(rim,axis=(0,1))/np.mean(crumb,axis=(0,1))
        fade = np.clip((h-.66)/.34,0,1)[...,None]
        crumb += (rim-crumb)*fade**2
        crumb += .042*model.noise(along*195,h*11,.19,18)[...,None]
        sides.append(texture(name,crumb))
    return [top,*sides]


def height(x,y,t,s):
    # Separate local shadows inside the actual fork impressions from the light gradient.
    light = colour(x,y)[...,1]
    local = sum(colour(x+i,y+j)[...,1] for i in (-2,0,2) for j in (-2,0,2))/9
    margin = np.minimum(y-np.interp(x,*FRONT_RAIL),np.interp(x,*BACK_RAIL)-y)
    margin = np.minimum(margin,70*np.minimum(s,1-s))
    roll = np.clip(1-margin/4.5,0,1)
    z = THICKNESS-1.93*roll**2-.48*roll
    z += (1-.72*roll)*np.clip((light-local)*5.2,-1.6,1.2)+.55*(local-.52)
    return z+.095*model.noise(x,y,.72,2)


def layer(group,mats,n,upper):
    # Graded spacing keeps the vertices at the two tips distinct.
    s = .5-.496*np.cos(np.linspace(0,np.pi,2*n+1))
    t,s = np.meshgrid(np.linspace(0,1,n+1),s,indexing='ij')
    x,y = coordinates(s,t)
    crown_uv = np.stack([.5+x.ravel()/80,.5+y.ravel()/52],axis=1)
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
    # Sample both side walls by distance around the outline. The grid on top
    # otherwise concentrates a whole row of vertices at each narrow tip.
    length = np.hypot(np.diff(bx,append=bx[0]),np.diff(by,append=by[0]))
    along = np.r_[0,np.cumsum(length)]/length.sum()
    perimeter = np.arange(6*n)/(6*n)
    bx,by,bz = [np.interp(perimeter,along,np.r_[v,v[0]]) for v in (bx,by,bz)]
    for _ in range(5):
        bx,by,bz = [.5*v+.25*(np.roll(v,1)+np.roll(v,-1)) for v in (bx,by,bz)]
    dx,dy = [np.roll(v,-2)-np.roll(v,2) for v in (bx,by)]
    norm = np.maximum(.001,np.hypot(dx,dy))
    side_uv = np.zeros((x.size,2))
    side_uv[border] = np.stack([along[:-1],np.ones(len(border))],axis=1)
    side_uv = side_uv.tolist()
    # Match the shoulder, near-vertical crumb and curled under edge of frame 3.
    for f in np.linspace(0,1,17)[1:]:
        level = (1-f)**1.18*(1+.48*f)
        variation = model.noise(bx+by*.4,by+level*7,1.18,7 if upper else 8)
        w = 1.8*np.sin(np.pi*f)**.84-.56*f*f+.18*variation
        points = list(zip(bx+dy*w/norm,by-dx*w/norm,bz*level))
        if len(shell.verts)==x.size:
            # Stitch nonuniform crown samples to the uniformly spaced rim.
            shell.last = []
            shell.ring(points)
            i = j = 0
            count = len(border)
            while i<count or j<count:
                p,q = int(border[i%count]),shell.last[j%count]
                if i<count and (j==count or along[i+1]<=(j+1)/count):
                    i += 1
                    shell.faces.append((p,int(border[i%count]),q))
                else:
                    j += 1
                    shell.faces.append((p,shell.last[j%count],q))
        else:
            shell.ring(points)
        side_uv.extend(zip(perimeter,np.full_like(bx,1-f)))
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
    uv[:3*top_count] = crown_uv[ids[:3*top_count]]
    # Unwrap the closing triangles across the repeat boundary.
    wall = uv[3*top_count:-3*len(border),0].reshape(-1,3)
    wall[(np.ptp(wall,axis=1)[:,None]>.5) & (wall<.5)] += 1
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
    layer(group,mats,n if master else 48,False)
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
