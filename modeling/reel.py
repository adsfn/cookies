"""Blender 5.3 background generator. Arguments after -- are the frame and output directory."""
from pathlib import Path
import sys
import math
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model

RINGS = 170
WEB_RINGS = 61
WIDTH_MM = 85
CENTER = (201, 255)
# Trace just inside the visible crust, excluding fingers and paper.
BOUNDARY = [
    (12,226),(23,186),(54,151),(88,104),(122,83),(152,76),(188,80),
    (219,87),(240,95),(272,100),(301,111),(334,137),(353,163),
    (379,208),(389,244),(389,274),(380,315),(364,350),(345,383),
    (314,405),(269,427),(233,436),(198,436),(164,429),(137,415),
    (110,405),(89,388),(64,362),(47,338),(34,300),(17,262)
]
CHOCOLATE = [(145,154,23,21),(91,247,24,23),(225,197,19,17),
             (259,256,19,17),(275,304,14,23),(293,211,10,18),
             (168,250,12,10),(192,338,17,7),(254,159,17,7)]
SALT = [(148,150),(164,159),(93,214),(113,269),(151,281),(230,304),
        (307,261),(187,181),(137,177),(218,207),(300,273)]
MM = WIDTH_MM / 380


def project(frame, rings):
    w,h = frame.size
    if (w,h) != (478,470):
        raise ValueError("Expected the 478 x 470 whole-cookie reference")
    pixels = np.empty(w*h*4, dtype=np.float32)
    frame.pixels.foreach_get(pixels)
    rgb = pixels.reshape(h,w,4)[::-1,:,:3]
    luminance = np.sqrt(rgb @ np.array([.25,.65,.1]))
    x,y = (np.asarray(BOUNDARY)-CENTER).T
    angles = np.arctan2(-y,x)
    radii = np.hypot(x,y)
    shell = model.Shell()
    coords = []
    rand = np.random.default_rng(425)
    for step in range(rings+1):
        count = max(1,5*step)
        a = (np.arange(count)+rand.uniform(-.16,.16,count))*math.tau/count
        r = step/rings
        distance = r*np.interp(a,angles,radii,period=math.tau)
        u = CENTER[0]+distance*np.cos(a)
        v = CENTER[1]-distance*np.sin(a)
        x,y = (u-CENTER[0])*MM,(CENTER[1]-v)*MM
        # Use broad filtered shading for folds. Preserve the individual chip crowns.
        col,row = np.rint(u).astype(int),np.rint(v).astype(int)
        tone = luminance[row,col]
        blur = sum(luminance[row+i,col+j] for i in (-3,0,3) for j in (-3,0,3))/9
        relief = 4.8*(blur-.48)+.95*(tone-blur)+.48*model.noise(x,y,3,8)
        for cx,cy,rx,ry in CHOCOLATE:
            d = ((u-cx)/rx)**2+((v-cy)/ry)**2
            f = np.exp(-1.3*d**2)
            relief = relief*(1-f) + (2.25-1.3*d)*f
        z = 17.4-5.4*r**2-4.3*r**9+relief
        z += 1.25*np.exp(-((r-.84)/.085)**2)
        shell.ring(list(zip(x,y,z)))
        coords.extend(zip(u/w,1-v/h))
    for scale,level,fold in [(1.013,.83,.98),(1.017,.55,.955),
                             (1.003,.29,.925),(.973,.10,.90),(.931,0,.88)]:
        shell.ring(list(zip(x*scale,y*scale,z*level)))
        coords.extend(zip((CENTER[0]+x/MM*fold)/w,1-(CENTER[1]-y/MM*fold)/h))
    shell.ring([(0,0,0)])
    coords.append((.42,.45))
    return shell,np.asarray(coords)


def create_cookie(frame, rings=RINGS):
    shell,uv = project(frame, rings)
    collection = bpy.data.collections.new("Reference cookie")
    bpy.context.scene.collection.children.link(collection)
    dough = model.material("Baked crumb",(1,1,1),.65,[frame],True)
    chip = model.material("Chocolate glaze",(1,1,1),.29,[frame],True)
    underside = model.material("Toasted underside",(.22,.085,.026),.71,master=True)
    cookie = shell.object("Banana bread | projected crown",collection,dough)
    mesh = cookie.data
    mesh.materials.append(chip)
    mesh.materials.append(underside)
    indices = np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',indices)
    mesh.uv_layers.new(name="Reel projection").data.foreach_set('uv',uv[indices].astype('f').ravel())
    centres = uv[indices].reshape(-1,3,2).mean(axis=1)
    u,v = centres[:,0]*478,(1-centres[:,1])*470
    slots = np.zeros(len(centres),dtype=np.int32)
    for cx,cy,rx,ry in CHOCOLATE:
        slots[((u-cx)/rx)**2+((v-cy)/ry)**2<.92]=1
    slots[-5*rings:]=2
    mesh.polygons.foreach_set('material_index',slots)
    mesh.update()
    salt = model.Shell()
    for i,(px,py) in enumerate(SALT):
        x,y = (px-CENTER[0])*MM,(CENTER[1]-py)*MM
        hit,point,_,_ = cookie.ray_cast((x*.001,y*.001,.04),(0,0,-1))
        if not hit:
            continue
        z = point.z*1000
        angle = np.arange(5)*math.tau/5+i
        size = .56+.29*math.sin(i*5)
        salt.last=[]
        salt.ring([(x,y,z-1)])
        for f,dz in [(1,-.12),(.93,.22),(.65,.42)]:
            salt.ring([(x+size*f*math.cos(t),y+.78*size*f*math.sin(t),
                        z+dz+.17*math.cos(t)) for t in angle])
        salt.ring([(x,y,z+.44)])
    crystal = model.material("Salt",(.95,.94,.88),.29,master=True)
    crystals = salt.object("Salt crystals",collection,crystal)
    return cookie, crystals


def bake_crown(cookie, frame):
    """Bake the visible top surface only, excluding the rest of the reel frame."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    mesh = cookie.data
    top_count = 5 * WEB_RINGS ** 2
    crown = bpy.data.meshes.new('Projection surface')
    crown.from_pydata([v.co for v in mesh.vertices], [],
                      [p.vertices[:] for p in mesh.polygons[:top_count]])
    target = bpy.data.objects.new('Bake surface', crown)
    scene.collection.objects.link(target)
    uv = crown.uv_layers.new(name='Projection')
    for loop in crown.loops:
        uv.data[loop.index].uv = mesh.uv_layers.active.data[loop.index].uv
    mat = bpy.data.materials.new('Capture albedo')
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    source = nodes.new('ShaderNodeTexImage')
    source.image = frame
    emission = nodes.new('ShaderNodeEmission')
    links.new(source.outputs['Color'], emission.inputs['Color'])
    links.new(emission.outputs[0], nodes.get('Material Output').inputs['Surface'])
    image = bpy.data.images.new('Banana crumb', *frame.size, alpha=False)
    output = nodes.new('ShaderNodeTexImage')
    output.image = image
    nodes.active = output
    crown.materials.append(mat)
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.bake(type='EMIT', margin=12, margin_type='EXTEND')
    bpy.data.objects.remove(target, do_unlink=True)
    image.file_format = 'JPEG'
    image.filepath_raw = str(model.OUT / 'banana-crumb.jpg')
    image.save(quality=95)
    return bpy.data.images.load(image.filepath_raw)


def export_web(frame):
    cookie, crystals = create_cookie(frame, WEB_RINGS)
    texture = bake_crown(cookie, frame)
    cookie.data.materials[0] = model.material('Crumb', (1,1,1), .68, [texture])
    cookie.data.materials[1] = model.material('Chocolate', (1,1,1), .32, [texture])
    cookie.data.materials[2] = model.material('Base', (.22,.085,.026), .71)
    crystals.data.materials[0] = model.material('Sea salt', (.86,.84,.79), .38)

    def pin(px, py):
        x, y = (px-CENTER[0])*MM*.001, (CENTER[1]-py)*MM*.001
        hit, point, _, _ = cookie.ray_cast((x,y,.04), (0,0,-1))
        if not hit:
            raise ValueError(f'Guide outside cookie at {px}, {py}')
        return [point.x, point.z, -point.y]

    cookie['centre'] = pin(*CENTER)
    cookie['edge'] = [v for x,y in BOUNDARY
                      for v in pin(.92*x+.08*CENTER[0], .92*y+.08*CENTER[1])]
    cookie['chip'] = [v for x,y,_,_ in CHOCOLATE for v in pin(x,y)]
    bpy.ops.export_scene.gltf(filepath=str(model.WEB/'banana-bread.glb'),
                              export_format='GLB', export_extras=True,
                              export_normals=False, export_yup=True)


if __name__ == "__main__":
    if not bpy.app.background:
        raise RuntimeError("Use Blender background mode")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model.OUT.mkdir(exist_ok=True, parents=True)
    source = Path(sys.argv[sys.argv.index("--")+1])
    if source.suffix == '.blend':
        # Read only the packed frame from the approved master.
        with bpy.data.libraries.load(str(source)) as (library, imported):
            imported.images = library.images
        export_web(next(image for image in imported.images if tuple(image.size)==(478,470)))
    else:
        reference = bpy.data.images.load(str(source))
        reference.pack()
        create_cookie(reference)
        bpy.context.scene.view_settings.exposure = -.85
        model.studio()
