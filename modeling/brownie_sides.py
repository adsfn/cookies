"""Bake the cut faces only. Blender 5.3 --background --factory-startup
--python modeling/brownie_sides.py -- original.glb output.glb
Use the finished brownie from bea3c00, before this pass.
"""
from pathlib import Path
import json
import struct
import sys
import tempfile

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from banana import noise

WIDTH, HEIGHT = 1536, 160


def bake(photo):
    # Continuous 240 mm perimeter, in the same orientation as the glTF UVs.
    h, w = photo.shape[:2]
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH]
    x, y = x * (240 / WIDTH), y * (24 / HEIGHT)
    grain = noise(x, y, .22, 3)
    crumb = noise(x, y, .66, 4)
    cloud = noise(x, y, 3.6, 1)
    # Vary the projection without repeating the same four cut faces.
    u = np.abs((x / 57 + .018 * cloud) % 2 - 1)
    v = np.clip(y / 24 + .045 * cloud + .012 * crumb, 0, 1)
    rgb = photo[(v*(h-1)).astype(int), (u*(w-1)).astype(int)]
    fleck = np.clip((grain + .35*crumb - 1.18)*.52, 0, 1)
    pore = np.clip((crumb + .35*grain - 1.05)*1.6, 0, 1)
    crust = np.clip((2.35 - y + .38*crumb + .24*cloud)*2, 0, 1)
    foot = np.clip((y - 21.8 + .35*crumb)*1.5, 0, 1)
    # Irregular sections of melted chips. Lower roughness only in their centres.
    rng = np.random.default_rng(627)
    chocolate = np.zeros_like(x)
    glint = np.zeros_like(x)
    for side in range(4):
        for j in range(5):
            cx = 60*side + 6 + 12*j + rng.uniform(-3, 3)
            cy = rng.uniform(4, 19)
            radius = rng.uniform(1.1, 3.3)
            dx = x - cx
            dy = y - cy + dx * rng.uniform(-.4, .4)
            dist = np.hypot(dx, dy * rng.uniform(1.1, 1.85))
            mask = np.clip((radius - dist + .27*crumb + .09*grain)*2, 0, 1)
            chocolate = np.maximum(chocolate, mask)
            edge = np.exp(-((dist-.73*radius)/.32)**2)
            glint = np.maximum(glint, edge*np.clip((-dy-.6*dx)/radius,0,1)*mask)
    shade = 1.12 + .09*cloud + .08*grain - .52*pore + .24*fleck
    shade += .25*crust - .24*foot
    color = (.72*rgb + .28*np.array([.32,.176,.113])) * shade[...,None]
    melt = np.array([.175,.092,.072]) * (1+.12*cloud+.06*grain)[...,None]
    melt += glint[...,None]*[.23,.17,.14]
    color += (melt-color)*chocolate[...,None]
    relief = .18*grain + .39*crumb - 1.34*pore + .52*fleck
    relief = relief*(1-.89*chocolate) + .28*chocolate + .51*crust
    dy, dx = np.gradient(relief)
    normal = np.stack([-dx, dy, np.ones_like(x)], axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    roughness = np.clip(.73+.055*grain+.14*pore-.48*chocolate, .19, .96)
    finish = np.stack([np.ones_like(x), roughness, np.zeros_like(x)], axis=2)
    return color, .5+.5*normal, finish


def jpeg(folder, name, data):
    path = folder / (name+'.jpg')
    image = bpy.data.images.new(name, WIDTH, HEIGHT, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((HEIGHT, WIDTH, 4), 'f')
    rgba[:,:,:3] = np.clip(data[::-1], 0, 1)
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(path)
    image.file_format = 'JPEG'
    image.save(quality=88)
    return path.read_bytes()


def finish(source, output, folder):
    # Keep the top, salt, guide pins and all other materials byte-for-byte.
    raw = source.read_bytes()
    length = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+length])
    binary = bytearray(raw[28+length:])
    views = doc['bufferViews']
    mat = next(i for i,m in enumerate(doc['materials']) if m['name']=='Cut crumb')
    part = next(p for mesh in doc['meshes'] for p in mesh['primitives'] if p['material']==mat)

    def attribute(key, size):
        acc = doc['accessors'][part['attributes'][key]]
        view = views[acc['bufferView']]
        return np.frombuffer(binary, '<f4', acc['count']*size, view['byteOffset']).reshape(-1,size)

    x, y, z = attribute('POSITION', 3).T * 1000
    uv = attribute('TEXCOORD_0', 2)
    # The finished mesh already splits the UVs at the +X/+Z corner.
    angle = np.mod(np.pi/4 - np.arctan2(z, x), 2*np.pi)/(2*np.pi)
    corner = np.isclose(x,z) & (x>0)
    angle[corner] = (uv[corner,0]>.5)
    uv[:,0] = angle
    uv[:,1] = 1 - y/24
    indices = doc['accessors'][part['indices']]
    faces = np.frombuffer(binary, '<u2', indices['count'], views[indices['bufferView']]['byteOffset']).reshape(-1,3)
    assert np.ptp(angle[faces],axis=1).max() < .02, 'Missing UV seam'

    # Keep a sharp rim, but even out the long vertical ridges from the perimeter.
    normals = attribute('NORMAL', 3)
    flat = np.stack([np.sign(x)*(np.abs(x)/31)**22, np.zeros_like(y),
                     np.sign(z)*(np.abs(z)/31)**22],axis=1)
    flat /= np.linalg.norm(flat,axis=1,keepdims=True)
    mix = .73*np.clip(np.minimum(y,22-y)/1.7,0,1)
    normals += (flat-normals)*mix[:,None]
    normals /= np.linalg.norm(normals,axis=1,keepdims=True)

    material = doc['materials'][mat]
    pbr = material['pbrMetallicRoughness']
    maps = [pbr['baseColorTexture'], material['normalTexture'], pbr['metallicRoughnessTexture']]
    ids = [doc['images'][doc['textures'][m['index']]['source']]['bufferView'] for m in maps]
    view = views[ids[0]]
    start = view['byteOffset']
    path = folder/'crumb.jpg'
    path.write_bytes(binary[start:start+view['byteLength']])
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = 'Non-Color'
    w,h = image.size
    pixels = np.empty((h,w,4),'f')
    image.pixels.foreach_get(pixels.ravel())
    replacement = {i:jpeg(folder,str(i),a) for i,a in zip(ids,bake(pixels[::-1,:,:3]))}

    packed = bytearray()
    for i,view in enumerate(views):
        offset = view['byteOffset']
        block = replacement.get(i, binary[offset:offset+view['byteLength']])
        view.update(byteOffset=len(packed),byteLength=len(block))
        packed.extend(block)
        packed.extend(bytes(-len(packed)%4))
    doc['buffers'][0]['byteLength'] = len(packed)
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    output.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(packed),len(header),b'JSON')
                       + header + struct.pack('<I4s',len(packed),b'BIN\0') + packed)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        finish(Path(sys.argv[-2]), Path(sys.argv[-1]), Path(folder))
