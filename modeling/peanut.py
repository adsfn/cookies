"""Blender background build. Arguments after -- are screenshots 1, 4, 6 and the output folder."""
from pathlib import Path
import sys
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model

STEM = 'peanut-butter-sandwiches'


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


# Side view 6 spans about 590 px across two 300 px rounds. Dimensions are
# estimates in mm. Texture coordinates continue around the curled-under rim.
HALF, R, THICK, GAP = 16.9, 18.35, 11.45, 2.6
MAP, RES = 62, 640

# Centre, local fork angle, and measured tine valleys in the two central
# rounds in photo 4. Coordinates are in pixels in the rotated photo frame.
PRESSES = [
    (378,527,30, (-54,-20,14,49), (-44,-11,21,54)),
    (466,338,20, (-46,-11,22,54), (-41,-11,22,51)),
]


def fold(t):
    return 1-abs(t%2-1)


def smooth(t):
    t = np.clip(t,0,1)
    return t*t*(3-2*t)


def mean_field(field,radius):
    # Separable box filter to separate directional light from local detail.
    for axis in (0,1):
        field = sum(np.roll(field,i,axis) for i in range(-radius,radius+1))/(2*radius+1)
    return field


def crown(x,y,index):
    cx,cy,angle,rows,cols = PRESSES[index]
    a = np.deg2rad(angle)
    u,v = -6.45*y,-6.45*x
    px,py = cx+u*np.cos(a)-v*np.sin(a),cy+u*np.sin(a)+v*np.cos(a)
    light = sample(faces,px,py)[...,1]
    relief = np.clip(light-mean_field(light,15),-.24,.23)
    # Both passes end at different places. Retain broken sections of the
    # ridges and the nine slightly squared pads where the tines crossed.
    cuts = []
    for k,(across,along,centres) in enumerate(((u,v,rows),(v,u,cols))):
        mask = np.zeros_like(x)
        bend = model.noise(x,y,3.7,13+index+7*k)*.86
        for j,centre in enumerate(centres):
            # The first impression on the left runs nearly up to the join.
            shift = (j-1.5)*.018*along + (1-index)*(-.062 if k else -.026)*along
            width = 8.5+.72*np.cos(3*j+k+index)+.45*model.noise(x,y,4,5+j)
            d = (across-centre+bend+shift)/width
            reach = 82+8*np.sin(2*j+k+index) - 23*(k==index)
            end = np.maximum(0,abs(along+6*np.cos(j+k*3))-reach)
            mask = np.maximum(mask,np.exp(-np.abs(d)**2.2-(end/17)**2))
        cuts.append(mask)
    depth = 1.65*cuts[0]+1.46*cuts[1]-1.11*cuts[0]*cuts[1]
    depth *= np.clip(.96+.12*model.noise(x,y,5,12+index)-.36*relief,.62,1.2)
    return depth,relief


def bake_round(index):
    y,x = np.mgrid[-MAP/2:MAP/2:RES*1j,-MAP/2:MAP/2:RES*1j]
    radius = np.hypot(x,y)
    depth,relief = crown(x,y,index)
    # Avoid projecting the filling, the other lobe or the board onto the rim.
    face = 1-smooth((radius-12.5)/3.7)
    depth *= 1-smooth((radius-12.5)/5.1)
    # Remove the side light in image 6 while keeping actual cracks, meal and
    # small pores from the right-hand biscuit. Vary the sampling on each half.
    u = x+.34*y+model.noise(x,y,3,18+index)*.7
    v = y-.34*x+model.noise(x,y,4,12+index)*.65
    strip_y = 158+221*fold(v/24+index*.48)
    strip_x = np.interp(strip_y,[158,229,325,379],[541,518,510,506])+fold(u/7)*61
    strip = sample(profile,strip_x,strip_y)[...,1]
    plate = sample(overhead,325+fold((x-y)/9)*197,722+fold((x+y)/6)*103)
    grain = strip*.68+plate[...,1]*.32
    grain = np.clip(grain-mean_field(grain,7),-.21,.21)
    crumb = .72*face*relief + (1-face*.45)*grain
    fleck = model.noise(x,y,.23,4+index)
    pores = np.clip(-fleck-1.9,0,1)
    meal = np.clip(model.noise(x,y,.34,index+11)-1.3,0,1)
    # Short splits radiate out from the shoulder as the dough spreads.
    angle = np.arctan2(y,x)+.018*model.noise(x,y,1.6,18)
    split = np.exp(-38*np.sin(9*angle+index+.06*fleck)**2)
    split *= np.exp(-((radius-18)/4)**2)*smooth(model.noise(x,y,4,21+index)+.12)
    toast = smooth((radius-11)/11)+.27*model.noise(x,y,3.5,17+index)
    # Warm almond shell, pale flour flecks, and darker valleys. Keep the
    # highlights free of the harsh light baked into the overhead photograph.
    cx,cy = PRESSES[index][:2]
    base = .65*np.median(plate.reshape(-1,3),axis=0)+.35*np.median(faces[cy-58:cy+58,cx-58:cx+58],axis=(0,1))
    tone = 1+.97*crumb+.04*fleck+.021*model.noise(x,y,1.7,index)-.2*pores-.16*split
    rgb = tone[...,None]*(base*[1.01,1.01,1.005]-toast[...,None]*[.04,.059,.06])
    rgb += meal[...,None]*[.145,.18,.23]
    rgb *= np.exp(-depth[...,None]*[.064,.11,.15])
    height = -depth+.96*crumb+.041*fleck-.13*pores-.33*split+.135*meal
    return rgb,height[...,None]


def biscuit(group,mat,side,upper,heights):
    seed = int(side>0)+2*int(not upper)
    index = (seed%2) if upper else 1-seed%2
    shell = model.Shell()
    uv = []
    n = 55 if upper else 31
    # Register each lobe independently. The bottom pair are turned over.
    angle = np.deg2rad([-6,5,174,-168][seed])
    def surface(distance,a):
        U,V = distance*np.cos(a-angle),distance*np.sin(a-angle)
        detail = sample(heights[index],(.5+U/MAP)*(RES-1),(.5+V/MAP)*(RES-1))[:,0]
        uv.extend(zip((.5+U/MAP+index)/2,.5+V/MAP))
        return detail

    for j in range(n+1):
        r = 13.4*j/n
        count = max(1,5*j)
        a = (np.arange(count)+.22*np.sin(2*j))*2*np.pi/count
        X,Y = r*np.cos(a),r*np.sin(a)
        grain = surface(r,a)
        z = THICK+.38*np.sin(.13*X+seed)*np.cos(.16*Y)-.86*(r/13.4)**2
        z += .12*model.noise(X,Y,1.18,seed+7)
        shell.ring(list(zip(X,Y,z+grain)))
    # Smooth shoulder, slightly flattened sides and a tighter turn underneath.
    for t in np.linspace(0,np.pi,22)[1:]:
        r = 13.4+(R-13.4)*np.sin(t)**.84
        level = .5+.5*np.cos(t)
        crumb = surface(13.4+5.22*t,a)
        rr = r+np.sin(t)*crumb+1.61*(1-level)**3
        height = z*level + np.cos(t)*crumb*min(1,level*5)
        shell.ring(list(zip(rr*np.cos(a),rr*np.sin(a),height)))
    shell.ring([(0,0,0)])
    uv.append(((index+.5)/2,.5))
    x,y,z = np.array(shell.verts).T
    # The four dough balls have different outlines. Compress the inner edges
    # together with a shallow valley across the centre of each cookie.
    w = .23*model.noise(x,y,5,seed+4)+.09*model.noise(x+.3*z,y,1,seed+3)
    w += .36*np.sin(3*np.arctan2(y,x)+seed)+.15*np.sin(y*.73-seed)
    radius = np.maximum(np.hypot(x,y),1)
    x = x*(1+w/radius)+side*HALF
    y = y*(1+w/radius)+.46*np.sin(seed*5)
    contact = side*x
    x = side*(.5*(contact+np.hypot(contact,.84))-.29)+.3*np.sin(y*.32)
    z -= 1.65*np.exp(-(x/1.8)**2)*np.clip(z/7,0,1)
    if not upper:
        x,y = x-.059*y-.74,y+.059*x+.33
    z = THICK+GAP+z if upper else THICK-z
    shell.verts = list(zip(x,y,z))
    obj = shell.object('Fork pressed round '+str(seed),group,mat)
    mesh = obj.data
    ids = np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',ids)
    coords = np.asarray(uv,'f')
    mesh.uv_layers.new(name='Rolled crust').data.foreach_set('uv',coords[ids].ravel())
    mesh.update()
    return obj


def filling(group):
    # A continuous spread, slightly off centre. The near edge gathers at
    # the join as in photos 1 and 6, with a rounded lip like photo 7.
    shell = model.Shell()
    shell.ring([(0,0,THICK-.75)])
    a = np.linspace(0,2*np.pi,352,endpoint=False)
    end = 33.7
    x = end*np.cos(a)
    y = np.sign(np.sin(a))*np.sqrt(np.maximum(0,(end**2-x*x)*(
        1-2*HALF/(np.hypot(end,4)+np.hypot(x,4)))))
    y -= np.sign(y)*1.3*np.exp(-(x/6.6)**2)
    drip = np.exp(-((x+1.75)/3.05)**2)*(y<0)
    spread = .034*np.sin(3*a+.41)+.024*np.sin(7*a)+.012*np.sin(13*a)
    for t in np.linspace(-np.pi/2,np.pi/2,17):
        c = np.cos(t)
        bulge = .918+spread+.072*c
        z = THICK+GAP/2+(GAP/2+.66)*np.sin(t)
        z += .24*np.sin(.37*x+y*.2)+.28*np.sin(5*a)*np.sin(t)+.09*np.sin(21*a+t)
        z -= drip*(2.65-1.4*np.sin(t))*c**1.3
        shell.ring(list(zip(x*bulge-.33,y*bulge-drip*4.1*c-.26,z)))
    shell.ring([(0,0,THICK+GAP+.8)])
    shell.object('Peanut butter',group,model.material('Peanut butter',(.66,.31,.092),.25))


def build():
    group = bpy.data.collections.new('Peanut butter sandwich')
    bpy.context.scene.collection.children.link(group)
    colors,heights = zip(bake_round(0),bake_round(1))
    atlas = texture('Almond crumb',np.concatenate(colors,axis=1))
    mat = model.material('Baked almond dough',(1,1,1),.78,[atlas])
    tops = [biscuit(group,mat,side,True,heights) for side in (-1,1)]
    for side in (-1,1):
        biscuit(group,mat,side,False,heights)
    filling(group)

    def pin(x,y):
        obj = tops[int(x>0)]
        hit,p,_,_ = obj.ray_cast((x*.001,y*.001,.04),(0,0,-1))
        if not hit:
            raise ValueError('Guide outside crown')
        return [p.x,p.z,-p.y]

    top = tops[0]
    top['centre'] = pin(-.6,0)
    top['edge'] = [v for side in (-1,1) for a in np.linspace(-1.95,1.95,14)
                   for v in pin(side*(HALF+15*np.cos(a)),15*np.sin(a))]
    top['chip'] = [v for x in (-19,-13,13,19) for y in (-5,5) for v in pin(x,y)]


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Use Blender background mode')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model.OUT.mkdir(parents=True,exist_ok=True)
    overhead = reference(Path(sys.argv[-4]),(2786,1260))
    faces = reference(Path(sys.argv[-3]),(793,833))
    profile = reference(Path(sys.argv[-2]),(989,736))
    build()
    bpy.ops.export_scene.gltf(filepath=str(model.OUT/(STEM+'.glb')),export_format='GLB',
                              export_image_format='JPEG',export_image_quality=95,
                              export_normals=False,export_yup=True,export_extras=True)
