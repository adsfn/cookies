"""Blender background build. Arguments after -- are screenshots 1, 6 and the output folder."""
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



# Side view 6: 590 px end-to-end, 95–110 px per biscuit, 20–28 px spread.
# All dimensions in mm, with an estimated length of 70 mm.
HALF, R, THICK, GAP = 16.45, 18.55, 11.6, 2.85
MAP = 62


def fold(t):
    return 1-abs(t%2-1)


def bake():
    # Unroll a clear strip of the right biscuit from frame 6. Remove the
    # directional lighting before wrapping the grain around the shoulder.
    y,x = np.mgrid[-31:31:640j,-31:31:640j]
    u = x+.34*y+model.noise(x,y,3,18)*.7
    v = y-.34*x+model.noise(x,y,4,12)*.65
    strip_y = 158+221*fold(v/24)
    strip_x = np.interp(strip_y,[158,229,325,379],[541,518,510,506])+fold(u/7)*61
    strip = sample(profile,strip_x,strip_y)
    # Mix in fine pores from the left edge of the cookie on the plate.
    plate = sample(overhead,325+fold((x-y)/9)*197,722+fold((x+y)/6)*103)
    grain = strip[...,1]*.79+plate[...,1]*.21
    broad = sum(np.roll(grain,(i,j),(0,1)) for i in (-8,-4,0,4,8)
                for j in (-8,-4,0,4,8))/25
    detail = np.clip(grain-broad,-.24,.21)
    tone = 1+1.34*detail+.036*model.noise(x,y,1.8,8)+.023*model.noise(x,y,.18,4)
    toast = np.clip((np.hypot(x,y)-13)/12,0,1)
    rgb = tone[...,None]*([.93,.775,.564]-toast[...,None]*[.03,.053,.074])
    # Darken the base of the impressions slightly in diffuse light.
    grooves = press(x,y)
    rgb *= np.exp(-grooves[...,None]*[.049,.078,.106])
    return texture('Almond crumb',rgb)


def press(x,y):
    # Two passes of four tines on each lobe, with rounded floors and ends.
    angle = -.15
    a,b = np.cos(angle),np.sin(angle)
    u = a*x+b*y+.16*model.noise(x,y,4,2)
    v = a*y-b*x+.18*model.noise(x,y,4,11)
    cuts = []
    for pass_id,(across,along) in enumerate(((u,v),(v,u))):
        mask = np.zeros_like(x)
        for j in range(4):
            centre = (j-1.5)*4.1+.42*np.sin(j*4+pass_id)
            width = 1.18+.11*np.cos(j)
            dist = (across-centre+.031*along*pass_id)/width
            end = np.maximum(0,abs(along+1.6*np.cos(pass_id))-11.9+1.35*np.sin(2*j))
            mask = np.maximum(mask,np.exp(-dist**2-(end/3.4)**2))
        cuts.append(mask)
    return 2.27*cuts[0]+1.96*cuts[1]-1.32*cuts[0]*cuts[1]


def biscuit(group,mat,side,upper):
    seed = int(side>0)+2*int(not upper)
    shell = model.Shell()
    uv = []
    # One continuous curve from pressed face to rounded wall and flat inner face.
    n = 54 if upper else 32
    for j in range(n+1):
        r = 14.5*j/n
        count = max(1,5*j)
        a = (np.arange(count)+.16*np.sin(2*j))*2*np.pi/count
        X,Y = r*np.cos(a),r*np.sin(a)
        angle = [-.15,.105,.23,-.08][seed]+.15
        U,V = np.cos(angle)*X+np.sin(angle)*Y,np.cos(angle)*Y-np.sin(angle)*X
        if seed%2:
            U,V = -U,-V
        cut = press(U,V)
        roll = r/14.5
        z = THICK+.48*np.sin(.13*X+seed)*np.cos(.16*Y)-1.42*roll**2
        z -= cut*(1-.25*roll**4)
        z += .105*model.noise(X,Y,.64,seed+7)
        shell.ring(list(zip(X,Y,z)))
        uv.extend(zip(U,V))
    for angle in np.linspace(0,np.pi,23)[1:]:
        r = 14.5+4.05*np.sin(angle)
        level = .5+.5*np.cos(angle)
        height = (z+cut*.75)*level-cut*.75*np.exp(-5*angle**2)
        shell.ring(list(zip(r*np.cos(a),r*np.sin(a),height)))
        uv_radius = 14.5+4.7*angle
        uv.extend(zip(uv_radius*U/14.5,uv_radius*V/14.5))
    shell.ring([(0,0,0)])
    uv.append((0,0))
    x,y,z = np.array(shell.verts).T
    # Flatten only the contact patch between dough balls; preserve a shallow
    # valley at their join. Lower biscuits sit just off register.
    w = .23*model.noise(x,y,4,seed+4)+.086*model.noise(x+.3*z,y,1,seed+3)
    radius = np.maximum(np.hypot(x,y),1)
    x = x*(1+w/radius)+side*HALF
    y = y*(1+w/radius)+.45*np.sin(seed*5)
    contact = side*x
    x = side*(.5*(contact+np.hypot(contact,.95))-.36)
    z -= 1.15*np.exp(-(x/1.55)**2)*np.clip(z/7,0,1)
    if not upper:
        x,y = x-.026*y-.5,y+.026*x+.22
    z = THICK+GAP+z if upper else THICK-z
    shell.verts = list(zip(x,y,z))
    obj = shell.object('Fork pressed round '+str(seed),group,mat)
    mesh = obj.data
    ids = np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',ids)
    coords = np.asarray(uv,'f')/MAP+.5
    mesh.uv_layers.new(name='Rolled crust').data.foreach_set('uv',coords[ids].ravel())
    mesh.update()
    return obj


def filling(group):
    # A single sheet forms two pools, with a soft overhang at the front join.
    shell = model.Shell()
    shell.ring([(0,0,THICK-.45)])
    a = np.linspace(0,2*np.pi,400,endpoint=False)
    x = 32.9*np.cos(a)
    y = np.sign(np.sin(a))*np.sqrt(np.maximum(0,16.45**2-(np.hypot(x,3.6)-HALF)**2))
    neck = np.exp(-(x/5.5)**2)
    y += np.sign(y)*neck*2.55
    drip = np.exp(-((x+.88)/3.1)**2)*(y<0)
    for angle in np.linspace(-np.pi/2,np.pi/2,16):
        c = np.cos(angle)
        bulge = .978+.031*np.sin(3*a+.4)+.014*np.sin(11*a)+.037*c
        z = THICK+GAP/2+(GAP/2+.37)*np.sin(angle)
        z = z+.24*np.sin(.37*x+y*.2)+.25*np.sin(5*a)*np.sin(angle)-drip*3.1*c**1.5
        shell.ring(list(zip(x*bulge,y*bulge-drip*3.15*c,z)))
    shell.ring([(0,0,THICK+GAP+.4)])
    shell.object('Peanut butter',group,model.material('Peanut butter',(.57,.273,.094),.235))


def build():
    group = bpy.data.collections.new('Peanut butter sandwich')
    bpy.context.scene.collection.children.link(group)
    mat = model.material('Baked almond dough',(1,1,1),.75,[bake()])
    tops = [biscuit(group,mat,side,True) for side in (-1,1)]
    for side in (-1,1):
        biscuit(group,mat,side,False)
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
    overhead = reference(Path(sys.argv[-3]),(2786,1260))
    profile = reference(Path(sys.argv[-2]),(989,736))
    build()
    bpy.ops.export_scene.gltf(filepath=str(model.OUT/(STEM+'.glb')),export_format='GLB',
                              export_normals=False,export_yup=True,export_extras=True)
