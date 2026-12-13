"""Blender background usage: --python modeling/fritter.py -- PHOTO_5 OUTPUT_DIR"""
from pathlib import Path
import math
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model

WIDTH_MM, HEIGHT_MM = 90, 35
MASTER, WEB = 142, 58
STEM = 'apple-fritters'
# Measurements on the 2752 px wide preview of photo 5.
CX, CY = 2070, 1960
MM = WIDTH_MM / 790
OUTLINE = [
    (1696,1830),(1737,1777),(1810,1710),(1846,1668),(1930,1647),
    (2000,1612),(2090,1591),(2156,1575),(2215,1607),(2256,1664),
    (2335,1698),(2401,1750),(2428,1802),(2441,1873),(2469,1936),
    (2460,2026),(2420,2084),(2378,2184),(2385,2250),(2342,2310),
    (2230,2389),(2155,2371),(2106,2360),(2031,2370),(1940,2371),
    (1888,2309),(1841,2226),(1794,2191),(1710,2130),(1683,2077),
    (1693,1975)]
APPLE = [(2040,1780),(2320,1812),(2106,2046),(1974,2152)]
# Elliptical folds and hollows in the photographed dough, amplitude in mm.
FOLDS = [(1860,1770,135,120,5),(2036,1775,51,58,-5),(2165,1702,80,110,4),
         (2275,1840,122,94,4),(1830,1980,142,97,4),(2000,1960,74,115,3),
         (2110,2040,76,50,-4),(2320,1973,98,72,4),(2220,2200,90,117,5),
         (1930,2140,90,104,4),(1982,2260,43,33,3),(1870,2200,47,83,-3)]
DX, DY = (np.asarray(OUTLINE) - (CX,CY)).T


def radius(a):
    return np.interp(a, np.arctan2(-DY,DX), np.hypot(DX,DY), period=math.tau)


def glaze_layer(x,y,rgb):
    # Separate the pale icing from the baked colour in the rack photograph.
    # The handheld reference has a much cooler, partly set sugar film.
    srgb = np.maximum(rgb,0)**(1/2.2)
    red,green,blue = srgb.transpose(2,0,1)
    pale = np.clip((.42-red+blue)/.25,0,1)
    tone = .28*red+.62*green+.1*blue
    # Remove small blown highlights before adding view-dependent reflections.
    average = sum(np.roll(tone,(i,j),(0,1)) for i in (-6,0,6) for j in (-6,0,6))/9
    tone = np.minimum(tone,average+.076)
    # A deeper deposit around the fold boundaries, broken up by the crumb.
    u = x+10*model.noise(x,y,39,14)+3*model.noise(x,y,11,2)
    v = y+12*model.noise(x,y,54,4)+3*model.noise(x,y,9,7)
    pool = np.zeros_like(tone)
    for px,py,sx,sy,depth in FOLDS:
        distance = np.hypot((CX+u-px)/sx,(CY-v-py)/sy)
        ridge = np.exp(-((distance-1.05)/.18)**2) if depth>0 else np.exp(-distance**2)
        pool = np.maximum(pool,ridge)
    patches = model.noise(u,v,49,28)+.38*model.noise(u,v,15,39)
    film = np.clip(.06+.51*pale+.37*pool+.19*patches,0,.92)
    film *= np.clip((tone-.18)/.23,.12,1)
    # Absorption darkens the exposed dough. Glaze scatters more light in
    # thick patches while still revealing the original apple markings.
    crust = srgb*[.68,.595,.615]
    milk = (.43+.46*tone)[...,None]*[1,.95,.965]
    colour = crust+(milk-crust)*film[...,None]
    # Restore half the original photo's warmth without changing the gloss map.
    colour = .5*(colour+srgb)
    return np.clip(colour,0,1)**2.2,film,film*(.64+.36*pool)


def pastry_texture(path):
    frame = bpy.data.images.load(str(path))
    w,h = frame.size
    if (w,h) != (2880,3840):
        raise ValueError('Use original portrait photo 5')
    pixels = np.empty(w*h*4, dtype='f')
    frame.pixels.foreach_get(pixels)
    y,x = np.mgrid[-480:480,-480:480]
    # Extend edge colours beyond the UV island to protect distant mip levels.
    f = np.minimum(1, radius(np.arctan2(y,x))/np.maximum(1,np.hypot(x,y)))
    col = np.rint((CX+x*f)*w/2752).astype(int)
    row = np.rint((CY-y*f)*h/3669).astype(int)
    rgba = pixels.reshape(h,w,4)[h-1-row,col]
    bpy.data.images.remove(frame)
    tone = np.sqrt(rgba[:,:,:3] @ [.25,.65,.1])
    rgba[:,:,:3],film,gloss = glaze_layer(x*f,y*f,rgba[:,:,:3])
    image = bpy.data.images.new('Vanilla glaze',960,960,alpha=False)
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(model.OUT/'glaze.jpg')
    image.file_format = 'JPEG'
    image.save(quality=95)
    bpy.data.images.remove(image)
    texture = bpy.data.images.load(str(model.OUT/'glaze.jpg'))
    texture.pack()
    np.save(model.OUT/'icing.npy',gloss.astype('f'))
    return texture, tone, film


def build(rings, texture, tone, film):
    shell, uv = model.Shell(), []
    rng = np.random.default_rng(72)
    for j in range(rings+1):
        n = max(1,5*j)
        a = (np.arange(n)+rng.uniform(-.13,.13,n))*math.tau/n
        r = j/rings
        d = radius(a)*r
        u,v = d*np.cos(a), d*np.sin(a)
        x,y = MM*u, MM*v
        i,k = (480+u).astype(int),(480+v).astype(int)
        blur = sum(tone[k+p,i+q] for p in (-8,0,8) for q in (-8,0,8))/9
        z = HEIGHT_MM-3-6*r**2-10*r**8 + 6*(blur-.65)
        z += 1.35*model.noise(x,y,7,18)+.32*model.noise(x,y,2,5)
        for px,py,sx,sy,depth in FOLDS:
            z += depth*np.exp(-((CX+u-px)/sx)**2-((CY-v-py)/sy)**2)
        z += .8*film[k,i]
        shell.ring(list(zip(x,y,z)))
        uv.extend(zip(.5+u/960,.5+v/960))
    for width,height,fold in [(1.018,.8,.96),(1.021,.57,.90),(.994,.31,.82),
                              (.947,.13,.76),(.89,.04,.7),(.81,0,.67)]:
        s = width+.016*np.sin(11*a+height*4)
        shell.ring(list(zip(x*s,y*s,z*height)))
        uv.extend(zip(.5+u*fold/960,.5+v*fold/960))
    shell.ring([(0,0,0)])
    uv.append((.5,.5))
    collection = bpy.data.collections.new('Apple fritter')
    bpy.context.scene.collection.children.link(collection)
    master = rings == MASTER
    glaze = model.material('Vanilla glaze',(1,1,1),.34,[texture],master)
    obj = shell.object('Glazed apple folds',collection,glaze)
    mesh = obj.data
    mesh.materials.append(model.material('Toasted foot',(.38,.16,.065),.63,master=master))
    for face in mesh.polygons[-5*rings:]:
        face.material_index = 1
    ids = np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    mesh.uv_layers.new(name='Glaze').data.foreach_set('uv',np.asarray(uv,'f')[ids].ravel())
    mesh.update()
    return obj


def export(obj):
    def pin(x,y):
        hit,p,_,_ = obj.ray_cast(((x-CX)*MM*.001,(CY-y)*MM*.001,.06),(0,0,-1))
        if not hit:
            raise ValueError('Pin outside pastry')
        return [p.x,p.z,-p.y]

    obj['centre'] = pin(CX,CY)
    obj['edge'] = [v for x,y in OUTLINE for v in pin(.9*x+.1*CX,.9*y+.1*CY)]
    obj['chip'] = [v for point in APPLE for v in pin(*point)]
    bpy.ops.export_scene.gltf(filepath=str(model.OUT/(STEM+'.glb')),export_format='GLB',
                              export_extras=True,export_normals=False,export_yup=True)


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Run in background mode')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model.OUT.mkdir(exist_ok=True,parents=True)
    data = pastry_texture(Path(sys.argv[-2]))
    web = build(WEB,*data)
    export(web)
    bpy.data.objects.remove(web,do_unlink=True)
    build(MASTER,*data)
    bpy.context.scene.view_settings.exposure = -1
    model.studio(STEM,lens=50,aim_height=.017)
