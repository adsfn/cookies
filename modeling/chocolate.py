"""Run in Blender background mode with the supplied photo folder and a build directory."""
from pathlib import Path
import sys
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import banana as model
from peanut import reference, sample, texture

if not bpy.app.background:
    raise RuntimeError('Run in background mode')
source, out = map(Path, sys.argv[-2:])
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
frame = reference(source/'5-Photo-5.jpg', (981,1280))
detail = reference(source/'2-Photo-2.jpg', (988,1280))

# Track the intact foreground cookie in photo 5. The other cookies touch its back edge.
cx, cy = 393, 1021
outline = [(226,1020),(231,985),(244,948),(262,920),(287,899),(311,883),
           (344,868),(371,859),(402,856),(435,862),(471,874),(498,896),
           (518,916),(536,944),(551,976),(557,1008),(555,1043),(547,1073),
           (533,1105),(514,1131),(485,1156),(456,1171),(427,1183),
           (393,1188),(360,1185),(327,1177),(294,1160),(269,1138),
           (250,1110),(235,1078),(228,1048)]
chunks = [[(315,1018),(322,980),(338,959),(380,936),(390,946),(402,1037),(333,1031)],
          [(444,953),(452,943),(473,949),(523,972),(534,985),(532,1017),
           (509,1036),(470,1047),(446,1044)],
          [(357,1147),(365,1129),(397,1119),(454,1096),(434,1136),(376,1181),(366,1177)]]
mm, rings, span = .208, 91, 468
angles = np.array(outline)-[cx,cy]
theta = np.arctan2(-angles[:,1],angles[:,0])
radius = np.linalg.norm(angles,axis=1)


def border(a):
    return np.interp(a,theta,radius,period=np.pi*2)


def chunk_distance(u,v,poly):
    sides = []
    for (x,y),(xx,yy) in zip(poly,poly[1:]+poly[:1]):
        sides.append(((xx-x)*(v-y)-(yy-y)*(u-x))/np.hypot(xx-x,yy-y))
    return np.minimum.reduce(sides)


def pocket(u,v,k):
    d = chunk_distance(u,v,chunks[k])
    if k==2:
        # The front sliver sits partly under a fold of dough.
        d -= 5+9*np.exp(-((u-389)/11)**2)+2*model.noise(u-cx,cy-v,8,17)
    return d


def bake():
    # Photo 2 resolves the lower fissures. Register by the ends of the chunks
    # and the baked rim, fading before the shadow from the cookie stacked on top.
    y,x = np.mgrid[-span/2:span/2:768j,-span/2:span/2:768j]
    a = np.arctan2(y,x)
    radius = np.hypot(x,y)
    rim = border(a)
    scale = np.minimum(1,rim/np.maximum(.01,radius))
    u,v = cx+x*scale,cy-y*scale
    rgb = sample(frame,u,v)
    px = np.interp(u,[226,278,315,357,402,444,509,557],[221,285,332,382,438,484,560,606])
    py = np.interp(v,[1035,1096,1129,1188],[946,1009,1041,1155])-.055*(u-393)
    fine = sample(detail,px,py)
    weight = np.clip((v-1056)/49,0,1)*np.clip((rim-radius)/20,0,1)
    weight *= np.clip((chunk_distance(u,v,chunks[2])*-1-2)/18,0,1)
    rgb += weight[...,None]*(fine-rgb)*.68
    # Counter the directional sunlight in the board view and enhance
    # small crumb shadows without lifting the dark chocolate.
    rgb *= np.clip(1.13-.19*x/165+.045*y/165,.92,1.32)[...,None]
    blur = sum(np.roll(rgb,(i,j),(0,1)) for i in (-4,0,4) for j in (-4,0,4))/9
    rgb += np.clip((rgb-blur)*.76,-.075,.065)
    # Continue the photographed crust around the rolled edge. Use local dough
    # colour, excluding deep shadows and chocolate, with independent crumb grain.
    band = radius-rim
    mask = band > -17
    X,Y = x[mask],y[mask]
    depth = band[mask]
    dough = np.median(rgb[(band > -22) & (band < -9) & (rgb[:,:,1] > .35)],axis=0)
    grain = model.noise(X,Y,1.3,16)
    toast = model.noise(X,Y,10,13)
    # Short, uneven fissures following the slope, as in the side view at 4s.
    angle = a[mask] + .009*model.noise(X,Y,5,11) + .003*grain
    split = model.noise(165*np.cos(angle),165*np.sin(angle),12,23)
    cracks = np.exp(-230*split**2)*np.clip(.38+toast*.47-depth*.016,0,1)
    shade = .98-.002*depth+.035*toast+.052*grain-.36*cracks
    fade = np.clip((depth+17)/18,0,1)
    rgb[mask] += (dough*shade[:,None]-rgb[mask])*(fade*fade*(3-2*fade))[:,None]
    return np.clip(rgb,0,1)


rgb = bake()
image = texture('Golden crumb',rgb)
tone = rgb[:,:,1]
blur = sum(np.roll(tone,(i,j),(0,1)) for i in (-6,0,6) for j in (-6,0,6))/9
height = np.clip((tone-blur)*3.5,-1.35,.82)+1.65*(blur-.44)
shell = model.Shell()
uv = []
for j in range(rings+1):
    # Space the final rings by distance along the curve, including their UVs.
    arc = max(0,j-68)*np.pi/(2*(rings-68))
    r = .82*j/68 if j<=68 else .82+.18*np.sin(arc)
    a = (np.arange(max(1,5*j))+.32*np.sin(j*2.2))*2*np.pi/max(1,5*j)
    x,y = border(a)*r*np.array([np.cos(a),np.sin(a)])
    u,v = cx+x,cy-y
    z = 12.7-1.4*r*r+.75*np.exp(-((r-.79)/.106)**2)
    # Roll the last 6 mm of the crown down a quarter ellipse.
    z -= 5.7*(1-np.cos(arc))
    extra = .18*border(a)*(arc-np.sin(arc))
    X,Y = x+extra*np.cos(a),y+extra*np.sin(a)
    z += (1-.75*np.sin(arc)**2)*sample(height[:,:,None],(.5+X/span)*767,(.5+Y/span)*767)[:,0]
    z += .2*model.noise(x,y,13,9)
    for k in range(len(chunks)):
        d = pocket(u,v,k)
        # Sink a pocket beneath each piece, keeping the lip of baked dough.
        t = np.clip((d+3)/9,0,1)
        z += (8.6-z)*t*t*(3-2*t)-.38*np.exp(-((d+2)/3)**2)
    shell.ring(list(zip(mm*x,mm*y,z)))
    uv.extend(zip(.5+X/span,.5+Y/span))
for arc in np.linspace(0,np.pi/2,17)[1:]:
    offset = extra+5.5*arc/mm
    X,Y = x+offset*np.cos(a),y+offset*np.sin(a)
    crumb = sample(height[:,:,None],(.5+X/span)*767,(.5+Y/span)*767)[:,0]
    inset = 5.6*(1-np.cos(arc))-.45*crumb*np.sin(2*arc)
    shell.ring(list(zip(mm*x-inset*np.cos(a),mm*y-inset*np.sin(a),z*(1-np.sin(arc)))))
    uv.extend(zip(.5+X/span,.5+Y/span))
shell.ring([(0,0,0)])
uv.append((.5,.5))
group = bpy.data.collections.new('Chocolate chip cookies')
scene.collection.children.link(group)
obj = shell.object('Cracked crown',group,model.material('Golden crumb',(1,1,1),.73,[image]))
mesh = obj.data
mesh.materials.append(model.material('Melted seam',(.044,.012,.008),.36))
mesh.materials.append(model.material('Toasted foot',(.23,.092,.027),.73))
ids = np.empty(len(mesh.loops),'i')
mesh.loops.foreach_get('vertex_index',ids)
coords = np.array(uv,'f')[ids]
mesh.uv_layers.new(name='Board projection').data.foreach_set('uv',coords.ravel())
x,y = (coords.reshape(-1,3,2).mean(axis=1).T-.5)*span
slots = np.zeros(len(x),'i')
for k in range(len(chunks)):
    slots[pocket(cx+x,cy-y,k)>0]=1
slots[5*rings*rings:]=0
slots[-5*rings:]=2
mesh.polygons.foreach_set('material_index',slots)
mesh.update()


chocolate = model.material('Dark chocolate',(.062,.019,.012),.275)


def chunk(k,poly):
    # Round the traced corners and space samples evenly along the perimeter.
    path = (np.array(poly)-[cx,cy])*[mm,-mm]
    ox,oy = path.mean(axis=0)
    path -= [ox,oy]
    for _ in range(4):
        delta = .21*(np.roll(path,-1,axis=0)-path)
        path = np.stack([path+delta,np.roll(path,-1,axis=0)-delta],axis=1).reshape(-1,2)
    path = np.vstack([path,path[0]])
    length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    level,tx,ty = [(14.35,.072,.055),(13.85,-.085,.024),(11.15,.036,.145)][k]
    part = model.Shell()

    def ring(r,drop,count=96):
        s = np.arange(count)*length[-1]/count
        dx,dy = [r*np.interp(s,length,col) for col in path.T]
        spread = .035*model.noise(dx,dy,2.7,7+k)
        x,y = ox+dx*(1+spread),oy+dy*(1+spread)
        z = level+tx*dx+ty*dy-.43*r*r-drop
        z += .18*model.noise(x,y,4,13+k)+.048*model.noise(x,y,1.35,21+k)
        z += .012*np.sin(6*(dy+.31*dx)+np.cos(dx)+.8*np.sin(dy)) * np.exp(-((dx-2)/4)**2)
        part.ring(list(zip(x,y,z)))

    # Soft crown, curved bevel and a spread of melted chocolate inside the lip.
    for j in range(25):
        ring(.81*j/24,0,max(1,4*j))
    for a in np.linspace(0,np.pi/2,10)[1:]:
        ring(.81+.19*np.sin(a),1.32*(1-np.cos(a)))
    ring(1.015,2)
    ring(1.065,2.7)
    ring(1.075,3.4)
    ring(.89,5)
    part.ring([(ox,oy,5)])
    return part.object('Chocolate chunk '+str(k),group,chocolate)


pieces = [chunk(k,poly) for k,poly in enumerate(chunks)]


def pin(x,y,surface=obj):
    hit,p,_,_ = surface.ray_cast((mm*x*.001,mm*y*.001,.04),(0,0,-1))
    assert hit
    return [p.x,p.z,-p.y]


obj['centre'] = pin(0,0)
obj['edge'] = [v for a in np.arange(24)*np.pi/12 for v in pin(149*np.cos(a),149*np.sin(a))]
obj['chip'] = [v for poly,part in zip(chunks,pieces) for x,y in [np.mean(poly,axis=0)]
               for v in pin(x-cx,cy-y,part)]
bpy.ops.export_scene.gltf(filepath=str(out/'chocolate-chip-cookies.glb'),export_format='GLB',
                          export_normals=False,export_extras=True,export_yup=True)
