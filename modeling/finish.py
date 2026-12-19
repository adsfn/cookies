"""Finish a clean set of pastry exports with Blender 5.3 in background mode.

Arguments after -- are the source assets folder and a separate output folder.
Pass --render before the source folder for editable Cycles scenes and previews.
"""
from pathlib import Path
import sys
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as studio

# Millimetres of perimeter variation, crust relief, pore strength, preview lens.
RECIPES = {
    'chocolate-chip-cookies': (.28, .11, .73, 74),
    'cookie': (.52, .37, .91, 64),
    'banana-bread': (.48, .44, .88, 61),
    'sweet-potato-brownies': (.26, .24, .67, 73),
    'apple-fritters': (.6, .33, .33, 53),
    'peanut-butter-sandwiches': (.18, .11, .68, 70),
    'cinnamon-bites': (.72, .27, .69, 97),
}
SOURCE, OUT = map(Path,sys.argv[-2:])
SEED = 213


def warp(p, stem):
    # A continuous field across neighbouring materials keeps seams and inclusions together.
    edge, relief, _, _ = RECIPES[stem]
    x,y,z = p.T
    r = np.maximum(1,np.hypot(x,y))
    u,v = x+.38*z,y-.32*z
    shoulder = studio.noise(u,v,7,12)+.32*studio.noise(u,v,2.6,5)
    crust = studio.noise(u,v,1.65,3)
    fold = np.abs(studio.noise(u,v,4.4,8)+.2*crust)
    dip = np.exp(-fold*fold*19)
    w = (edge*shoulder+relief*(.32*crust-.62*dip))*np.minimum(r/17,1)
    rise = relief*(.62*crust+.45*shoulder-1.24*dip)*np.clip(z/4,0,1)
    if stem=='cinnamon-bites':
        # Flatten the foot, give the crown a slight lean and tuck in the lower fold.
        w -= .86*np.exp(-((z-5-.8*shoulder)/1.55)**2)
        rise += np.clip(z/23,0,1)*(.056*x-.024*y)
    return p+np.column_stack([x*w/r,y*w/r,rise])


def sculpt(obj,stem):
    mesh = obj.data
    points = np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',points)
    world = np.array(obj.matrix_world)
    p = points.reshape(-1,3)@world[:3,:3].T+world[:3,3]
    oat = stem=='cookie'
    if oat:
        p = p[:,[0,2,1]]*[1,1,-1]+[0,0,9.38]
    else:
        p *= 1000
    if obj.name=='Sugar crystals':
        # Preserve contact at the centre while varying grain size and slant.
        rng = np.random.default_rng(SEED)
        grains = p.reshape(-1,5,3)
        centres = grains[:,:4].mean(axis=1,keepdims=True)
        grains[:] = centres+(grains-centres)*rng.uniform(.55,1.38,(len(grains),1,3))
    # Preserve smooth melt contours on the chocolate and sandwich filling.
    if not obj.name.startswith('Chocolate chunk ') and obj.name != 'Peanut butter':
        p = warp(p,stem)
    if oat:
        p = (p-[0,0,9.38])[:,[0,2,1]]*[1,-1,1]
    else:
        p /= 1000
    # Darken crevices using concavity at each vertex. Weld coincident UV seam
    # positions for this calculation only, leaving the original topology intact.
    if 'salt' not in obj.name.lower() and 'crystals' not in obj.name.lower():
        xyz = p[:,[0,2,1]]*[1,1,-1] if oat else p*1000
        positions,idx = np.unique(xyz.round(4),axis=0,return_inverse=True)
        idx = idx.ravel()
        tris = np.empty(len(mesh.loops),'i')
        mesh.loops.foreach_get('vertex_index',tris)
        faces = idx[tris].reshape(-1,3)
        a,b,c = positions[faces].transpose(1,0,2)
        normal = np.cross(b-a,c-a)
        normals = np.zeros_like(positions)
        np.add.at(normals,faces.ravel(),normal.repeat(3,axis=0))
        edges = np.roll(faces,-1,axis=1).ravel()
        delta = positions[edges]-positions[faces.ravel()]
        offset = np.zeros_like(positions)
        np.add.at(offset,faces.ravel(),delta)
        scale = np.maximum(.001,np.linalg.norm(normals,axis=1)*np.bincount(faces.ravel(),minlength=len(positions)))
        shadow = np.clip((normals*offset).sum(axis=1)/scale,0,.45)[idx]
        x,y,z = xyz.T
        toast = np.clip(.45+.37*studio.noise(x+.3*z,y,5,9)+.13*studio.noise(x,y,1,4),0,1)
        if stem in ('apple-fritters','cookie'):
            toast *= .52
        fade = np.exp(-shadow[:,None]*[.84,1,1.16]-toast[:,None]*[.07,.19,.29])
        colors = mesh.color_attributes.new(name='Crust shade',type='BYTE_COLOR',domain='POINT')
        colors.data.foreach_set('color',np.column_stack([fade,np.ones(len(fade))]).astype('f').ravel())
        mesh.color_attributes.active_color = colors
    local = (p-world[:3,3])@np.linalg.inv(world[:3,:3]).T
    mesh.vertices.foreach_set('co',local.astype('f').ravel())
    mesh.update()
    if 'crystals' not in obj.name.lower() and 'salt' not in obj.name.lower():
        # Weight the light across neighbouring facets without rounding the mesh.
        mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),dtype=bool))
        mesh.set_sharp_from_angle(angle=np.deg2rad(61))
        modifier = obj.modifiers.new('Weighted crust normals','WEIGHTED_NORMAL')
        modifier.keep_sharp = True
        modifier.weight = 19
    for key in ('edge','chip','centre'):
        if key=='chip' and stem=='chocolate-chip-cookies':
            continue
        if key in obj:
            pins = np.array(obj[key]).reshape(-1,3)
            q = warp(pins[:,[0,2,1]]*[1000,-1000,1000],stem)
            obj[key] = (q[:,[0,2,1]]*[.001,.001,-.001]).ravel().tolist()


def sandwich_shadows(objects):
    """Bake occlusion between the rounds and filling for the unshadowed viewer."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    vertices, triangles = [], []
    for obj in objects:
        start = len(vertices)
        vertices.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        triangles.extend(tuple(start+i for i in f.vertices) for f in obj.data.polygons)
    tree = BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
    # Evenly spaced directions on a sphere, weighted by incidence at each vertex.
    i = np.arange(64)
    z = 1-2*(i+.5)/len(i)
    r = np.sqrt(1-z*z)
    a = i*np.pi*(3-np.sqrt(5))
    rays = [Vector(v) for v in zip(r*np.cos(a),r*np.sin(a),z)]
    for obj in objects:
        rotation = obj.matrix_world.to_3x3().inverted().transposed()
        colors = obj.data.color_attributes['Crust shade'].data
        for v,color in zip(obj.data.vertices,colors):
            normal = (rotation @ v.normal).normalized()
            pos = obj.matrix_world @ v.co + .00007*normal
            blocked = 0.
            for ray in rays:
                weight = normal.dot(ray)
                if weight > 0:
                    distance = tree.ray_cast(pos,ray,.012)[3]
                    if distance is not None:
                        blocked += weight*(1-distance/.012)
            occlusion = min(1,blocked*4/len(rays))
            red,green,blue,_ = color.color
            color.color = (red*(1-.82*occlusion),green*(1-.91*occlusion),blue*(1-.96*occlusion),1)


def field(image, strength, max_size=640):
    # Combine actual toasted patches with small pits and discontinuous hairline fissures.
    w,h = image.size
    pixels = np.empty(w*h*4,'f')
    image.pixels.foreach_get(pixels)
    k = min(1,max_size/max(w,h))
    y,x = np.mgrid[:max(32,round(h*k)),:max(32,round(w*k))]
    rgb = pixels.reshape(h,w,4)[np.minimum((y/k).astype(int),h-1),
                                 np.minimum((x/k).astype(int),w-1),:3]
    luma = np.sqrt(rgb@[.25,.65,.1])
    mean = sum(np.roll(luma,(i,j),(0,1)) for i in (-4,0,4) for j in (-4,0,4))/9
    grain = studio.noise(x,y,1.35,21)
    pits = np.maximum(0,studio.noise(x,y,2.25,11)-.89)
    ridges = studio.noise(x,y,19,7)+.15*studio.noise(x,y,4,17)
    cracks = np.exp(-95*ridges**2)*np.clip(.84-mean+.6*studio.noise(x,y,27,1),0,1)
    height = strength*(1.84*(luma-mean)+.09*grain-.5*pits-.55*cracks)
    dy,dx = np.gradient(height)
    normals = np.stack([-dx,-dy,np.ones_like(dx)],axis=2)
    normals /= np.linalg.norm(normals,axis=2,keepdims=True)
    rough = np.clip(.88+.28*(mean-luma)+.055*grain+.1*pits-.08*mean,.5,1)
    return .5+.5*normals, rough


def data_image(label,rgb):
    h,w = rgb.shape[:2]
    im = bpy.data.images.new(label,w,h,alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    buf = np.ones((h,w,4),'f')
    buf[:,:,:3] = rgb
    im.pixels.foreach_set(buf.ravel())
    im.filepath_raw = str(OUT/(label+'.jpg'))
    im.file_format = 'JPEG'
    im.save()
    image = bpy.data.images.load(im.filepath_raw)
    image.colorspace_settings.name = 'Non-Color'
    image.pack()
    return image


def finish(mat,stem,index):
    tree = mat.node_tree
    bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    inputs = bs.inputs
    base = inputs['Base Color']
    if stem=='cookie':
        image = bpy.data.images.load(str(SOURCE/'cookie-oat-date.jpg'))
        image.pack()
    elif base.is_linked:
        image = base.links[0].from_node.image
    else:
        if mat.name in ('Sugar','Salt','Sea salt'):
            inputs['Roughness'].default_value = .32
            base.default_value = (.88,.76,.57,1) if mat.name=='Sugar' else (.95,.93,.86,1)
        return
    strength = RECIPES[stem][2]
    if 'Chocolate' in mat.name or 'chocolate' in mat.name:
        strength = .055 if stem == 'chocolate-chip-cookies' else .16
    # The sandwich atlas holds two independent 640 px rounds side by side.
    normal,rough = field(image,strength,1280 if stem=='peanut-butter-sandwiches' else 640)
    rough *= np.clip(inputs['Roughness'].default_value*1.16,.45,1)
    if stem=='apple-fritters' and (SOURCE/'icing.npy').is_file():
        film = np.load(SOURCE/'icing.npy')
        y,x = np.indices(rough.shape)
        coat = film[y*film.shape[0]//rough.shape[0],x*film.shape[1]//rough.shape[1]]
        # Pooled icing reflects a tighter highlight than the exposed crust.
        rough = np.clip(.58-.45*coat+.09*(rough-.33),.23,.63)
        normal[:,:,:2] = .5+(normal[:,:,:2]-.5)*(1-.7*coat[...,None])
    name = f'{stem}-{index}'
    def node(kind,x,y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n
    detail = node('TexImage',-930,-420)
    detail.image = data_image(name+'-relief',normal)
    bump = node('NormalMap',-500,-420)
    tree.links.new(detail.outputs[0],bump.inputs['Color'])
    tree.links.new(bump.outputs[0],inputs['Normal'])
    orm = node('TexImage',-930,-760)
    channels = np.stack([np.ones_like(rough),rough,np.zeros_like(rough)],axis=2)
    orm.image = data_image(name+'-finish',channels)
    separate = node('SeparateColor',-500,-760)
    tree.links.new(orm.outputs[0],separate.inputs[0])
    tree.links.new(separate.outputs[1],inputs['Roughness'])
    tree.links.new(separate.outputs[2],inputs['Metallic'])
    return bs,image,strength


def run(stem):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE/(stem+'.glb')),import_shading='FLAT')
    bpy.context.view_layer.update()
    objects = [o for o in bpy.context.scene.objects if o.type=='MESH']
    for obj in objects:
        sculpt(obj,stem)
    if stem=='peanut-butter-sandwiches':
        sandwich_shadows(objects)
    surfaces = [finish(m,stem,i) for i,m in enumerate(bpy.data.materials) if m.users]
    # Three.js reads COLOR_0. Blender's default material mode puts a white
    # placeholder there when the shading layer is only wired up for Cycles.
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',
                              export_vertex_color='ACTIVE' if stem=='peanut-butter-sandwiches' else 'MATERIAL',
                              export_normals=True,export_apply=True,export_extras=True,export_yup=True)
    if '--render' not in sys.argv:
        return
    for bs,image,strength in filter(None,surfaces):
        inputs = bs.inputs
        if stem=='cookie':
            tree = bs.id_data
            tex = tree.nodes.new('ShaderNodeTexImage')
            tex.image = image
            tree.links.new(tex.outputs[0],inputs['Base Color'])
        if strength>.4:
            inputs['Subsurface Weight'].default_value = .055
            inputs['Subsurface Scale'].default_value = .0012
    shaded = set()
    for obj in objects:
        if 'Crust shade' in obj.data.color_attributes:
            for mat in obj.data.materials:
                if mat in shaded:
                    continue
                shaded.add(mat)
                tree = mat.node_tree
                shade = tree.nodes.new('ShaderNodeVertexColor')
                shade.layer_name = 'Crust shade'
                mix = tree.nodes.new('ShaderNodeMixRGB')
                mix.blend_type = 'MULTIPLY'
                mix.inputs[0].default_value = 1
                base = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color']
                if base.is_linked:
                    tree.links.new(base.links[0].from_socket,mix.inputs[1])
                else:
                    mix.inputs[1].default_value = base.default_value
                tree.links.new(shade.outputs[0],mix.inputs[2])
                tree.links.new(mix.outputs[0],base)
        if stem=='cookie':
            obj.rotation_euler.x = -np.pi/2
            obj.scale = (.00175,.00154,.00175)
            obj.location.z = .0145
        for mat in obj.data.materials:
            if mat.name in ('Sugar','Sea salt','Salt'):
                mat.node_tree.nodes.get('Principled BSDF').inputs['Transmission Weight'].default_value = .28
    bpy.context.view_layer.update()
    bpy.context.scene.view_settings.exposure = -.61
    studio.studio(stem,lens=RECIPES[stem][3],aim_height=.013)


if __name__=='__main__':
    if not bpy.app.background or SOURCE.resolve()==OUT.resolve():
        raise RuntimeError('Use background mode and a separate destination')
    OUT.mkdir(parents=True,exist_ok=True)
    selected = [key for key in RECIPES if (SOURCE/(key+'.glb')).is_file()]
    if not selected:
        raise ValueError('No matching unfinished pastry exports')
    for recipe in selected:
        run(recipe)
