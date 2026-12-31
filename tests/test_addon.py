"""Test the add-on from an installable zip.

    blender --background --factory-startup --python-exit-code 1 \\
        --python tests/test_addon.py -- edge_length_loops-1.3.0.zip

The test installs the add-on into the active Blender profile. To leave yours
untouched, point the BLENDER_USER_RESOURCES variable to an empty folder.
"""
import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector, Euler
bpy.ops.wm.read_factory_settings(use_empty=True)
z=os.path.abspath(sys.argv[sys.argv.index('--')+1])
print(bpy.ops.extensions.package_install_files(filepath=z,repo='user_default',enable_on_install=True))
assert hasattr(bpy.types.Scene,'edge_length_loops')
D=[2,2,1.73,1.58,1.57,2,1.52,1.79,2.3,1.68,2.28,1.77,2]
S=[0,0,-.13,-.07,-.2,0,.12,.08,.03,0,0,.03,0]
def run(name,tops,bots,M=Matrix(),closed=False,tri=False,L=2,d='AUTO',expect=None,err=None,mut=None,m='LOCAL'):
    n=len(tops); me=bpy.data.meshes.new(name)
    f=[]
    for i in range(n if closed else n-1):
        j=(i+1)%n
        f+= [(i,j,n+i),(j,n+j,n+i)] if tri else [(i,j,n+j,n+i)]
    me.from_pydata([tuple(p) for p in tops+bots],[],f)
    o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); o.matrix_world=M
    bpy.context.view_layer.objects.active=o; bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='VERT')
    def sel(r):
        bpy.ops.mesh.select_all(action='DESELECT')
        bm=bmesh.from_edit_mesh(me); bm.verts.ensure_lookup_table()
        for i in r: bm.verts[i].select=True
        bm.select_flush(True); bmesh.update_edit_mesh(me)
    sel(range(n)); assert bpy.ops.mesh.edge_length_mark_start()=={'FINISHED'}
    sel(mut or range(n,2*n))
    try:
        r=bpy.ops.mesh.edge_length_apply(length=L,direction=d,measure=m); msg=None
    except RuntimeError as e: msg=str(e).strip()
    if err: assert msg and err in msg,(name,msg); print('ok error:',msg)
    else:
        assert not msg,(name,msg)
    bpy.ops.mesh.edge_length_show_start()
    bm=bmesh.from_edit_mesh(me); assert [v.index for v in bm.verts if v.select]==list(range(n))
    bpy.ops.object.mode_set(mode='OBJECT')
    W=[M@v.co for v in me.vertices]
    for i in range(n): assert (W[i]-M@Vector(tops[i])).length<1e-5
    if not err:
        for i in range(n):
            e=W[n+i]-W[i]
            got=e.length if m=='GLOBAL' else (me.vertices[n+i].co-me.vertices[i].co).length
            assert abs(got-L)<1e-4,(name,i,got)
            want=(M@Vector(bots[i])-M@Vector(tops[i])).normalized() if d=='EDGE' else Vector(expect)
            assert (e.normalized()-want).length<1e-3,(name,i,e)
        print('ok',name)
    return o
X=[Vector((i-6,0,0)) for i in range(13)]
run('strip top view',X,[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],expect=(0,-1,0))
run('strip front view',X,[Vector((p.x+s,0,-l)) for p,l,s in zip(X,D,S)],expect=(0,0,-1),L=.5)
run('Z axis',X,[Vector((p.x+s,.1,-l)) for p,l,s in zip(X,D,S)],expect=(0,0,-1),d='Z')
run('triangulated',X,[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],expect=(0,-1,0),tri=True)
M=Matrix.LocRotScale(Vector((3,1,2)),Euler((0,0,math.pi/2)),Vector((2,3,.5)))
for m in ('LOCAL','GLOBAL'): run('rotation+scale '+m,m=m,tops=X,bots=[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],M=M,expect=(1,0,0))
for m in ('LOCAL','GLOBAL'): run('scale 1/7.02 '+m,X,[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],M=Matrix.Scale(1/7.02,4),L=1,m=m,expect=(0,-1,0))
C=[Vector((math.cos(a),math.sin(a),0)) for a in [i*math.tau/12 for i in range(12)]]
run('cylinder',C,[p*1.2+Vector((0,0,-l)) for p,l in zip(C,D)],closed=True,expect=(0,0,-1))
A=C[:7]
run('arc wall',A,[p*1.1+Vector((0,0,-l)) for p,l in zip(A,D)],expect=(0,0,-1))
run('flat arc',A,[p+Vector((.1,-3-l,0)) for p,l in zip(A,D)],expect=(0,-1,0))
B=[p+Vector((0,-1,0)) for p in X]
run('count',X,B,mut=range(13,20),err='same number')
run('wrong axis',X,B,d='Z',err='Z axis')
run('flat ring',C,[p*2 for p in C],closed=True,err='clear side')
# follow edges: each edge keeps its own direction
bots=[Vector((p.x+s,-l,l*.3)) for p,l,s in zip(X,D,S)]
for tri in (False,True): run('follow edges tri=%s'%tri,X,bots,d='EDGE',tri=tri)
run('follow edges shorten',X,bots,d='EDGE',L=.5)
for m in ('LOCAL','GLOBAL'): run('follow edges rotation+scale '+m,X,bots,M=M,d='EDGE',m=m)
run('follow edges cone',C,[p*1.2+Vector((0,0,-l)) for p,l in zip(C,D)],closed=True,d='EDGE')
run('follow edges flat ring',C,[p*2 for p in C],closed=True,d='EDGE')
run('follow edges zero',X,[X[0]]+B[1:],d='EDGE',err='zero length')
# angle: applied at 50 and then at the wanted angle, to make sure it does not add up
TS=bpy.context.scene.tool_settings; CUR=bpy.context.scene.cursor
sn=lambda g: math.sin(math.radians(g)); cs=lambda g: math.cos(math.radians(g))
def tilt(name,tops,bots,g,base,out,closed=False,M=Matrix(),m='LOCAL',tri=False,L=2,pivot='MEDIAN_POINT',cursor=(0,0,0),active=None):
    """base(i), out(i): expected scene directions at 0 and 90 degrees."""
    TS.transform_pivot_point=pivot; CUR.location=cursor
    o=run(name+' base',tops,bots,M=M,closed=closed,tri=tri,L=L,d='EDGE',m=m)
    n=len(tops); me=o.data
    for i in range(n): me.vertices[n+i].co=bots[i]
    bpy.ops.object.mode_set(mode='EDIT')
    for a in (50,g,g):
        bm=bmesh.from_edit_mesh(me); bm.verts.ensure_lookup_table()
        for v in bm.verts: v.select=v.index>=n
        bm.select_flush(True); bm.select_history.clear()
        if active is not None: bm.select_history.add(bm.verts[n+active])
        assert bpy.ops.mesh.edge_length_apply(length=L,direction='ANGLE',angle=math.radians(a),measure=m)=={'FINISHED'}
        bm=bmesh.from_edit_mesh(me); bm.verts.ensure_lookup_table()
        for i in range(n):
            p,q=bm.verts[i].co,bm.verts[n+i].co
            assert (p-Vector(tops[i])).length<1e-5
            e=M@q-M@p; got=e.length if m=='GLOBAL' else (q-p).length
            assert abs(got-L)<1e-4,(name,a,i,got)
            w=Vector(base(i))*cs(a)+Vector(out(i))*sn(a)
            assert (e.normalized()-w).length<3e-3,(name,a,i,e.normalized(),w)
    bpy.ops.object.mode_set(mode='OBJECT'); print('ok',name)
def tan(P,i,closed=False):
    n=len(P); s=lambda a: (P[(a+1)%n]-P[a%n]).normalized()
    if closed: return (s(i-1)+s(i)).normalized()
    return (s(max(i-1,0))+s(min(i,n-2))).normalized()
Z=Vector((0,0,1)); down=lambda i: -Z
flat=[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)]
# straight strip: tilts out of its plane, to the side of the mesh normal
for g in (0,30,-45,85): tilt('angle strip %d'%g,X,flat,g,lambda i:(0,-1,0),down)
tilt('angle reversed order',X[::-1],flat[::-1],30,lambda i:(0,-1,0),lambda i: Z)
tilt('angle triangulated',X,flat,30,lambda i:(0,-1,0),down,tri=True)
tilt('angle strip cursor above',X,flat,30,lambda i:(0,-1,0),down,pivot='CURSOR',cursor=(0,0,5))
tilt('angle strip cursor below',X,flat,30,lambda i:(0,-1,0),lambda i: Z,pivot='CURSOR',cursor=(0,0,-5))
for m in ('LOCAL','GLOBAL'): tilt('angle rotation+scale '+m,X,flat,30,lambda i:(1,0,0),down,M=M,m=m)
# cylinder: opens outwards
cyl=[p*1.2+Vector((0,0,-l)) for p,l in zip(C,D)]
for g in (0,30,-20,80): tilt('angle cylinder %d'%g,C,cyl,g,down,lambda i: C[i],closed=True)
for pv in ('BOUNDING_BOX_CENTER','INDIVIDUAL_ORIGINS'): tilt('angle cylinder '+pv,C[::-1] if pv[0]=='B' else C,cyl[::-1] if pv[0]=='B' else cyl,30,down,(lambda i: C[::-1][i]) if pv[0]=='B' else (lambda i: -C[i]),closed=True,pivot=pv)
tilt('angle flat ring',C,[p*2 for p in C],30,lambda i: C[i],lambda i: -Z,closed=True,pivot='CURSOR',cursor=(0,0,5))
# S-shaped wall: each edge follows its own normal and none flips
W=[Vector((x/3,.5*math.sin(x/2),0)) for x in range(-6,7)]
wall=[p+Vector((.7*s,.2,-l)) for p,l,s in zip(W,D,S)]
left=lambda i: Z.cross(tan(W,i))
right=lambda i: -left(i)
for g in (0,30,80):
    tilt('angle S wall cursor right %d'%g,W,wall,g,down,left,pivot='CURSOR',cursor=(0,-9,0))
    tilt('angle S wall cursor left %d'%g,W,wall,g,down,right,pivot='CURSOR',cursor=(0,9,0))
tilt('angle S wall active',W,wall,30,down,left,pivot='ACTIVE_ELEMENT',active=3)
tilt('angle S wall normals',W,wall,30,down,left,pivot='INDIVIDUAL_ORIGINS')
# S-shaped flat strip: at 0 degrees each edge is perpendicular to the curve
tilt('angle S flat',W,[p+Vector((.1,-l,0)) for p,l in zip(W,D)],30,right,down,pivot='CURSOR',cursor=(0,0,5))
# arc wall opens away from its center
tilt('angle arc wall',A,[p*1.1+Vector((0,0,-l)) for p,l in zip(A,D)],70,down,lambda i: tan(A,i).cross(Z))
# not flat closed loop
R=[p+Vector((0,0,.3*math.sin(3*k))) for k,p in enumerate(C)]
o=run('wavy ring base',R,[p+Vector((0,0,-2)) for p in R],closed=True,d='EDGE')
TS.transform_pivot_point='MEDIAN_POINT'; bpy.ops.object.mode_set(mode='EDIT')
bm=bmesh.from_edit_mesh(o.data)
for v in bm.verts: v.select=v.index>=12
bm.select_flush(True); bpy.ops.mesh.edge_length_apply(length=1,direction='ANGLE',angle=math.radians(40))
bm=bmesh.from_edit_mesh(o.data); bm.verts.ensure_lookup_table()
for i in range(12):
    e=bm.verts[12+i].co-bm.verts[i].co; assert abs(e.length-1)<1e-4 and e.dot(C[i])>.3 and e.z<0,(i,e)
bpy.ops.object.mode_set(mode='OBJECT'); print('ok wavy ring')
# numbers stored in files saved with 1.0.2
items=bpy.context.scene.edge_length_loops.bl_rna.properties['direction'].enum_items
assert [items[k].value for k in ('AUTO','X','Y','Z')]==[0,1,2,3]
bpy.context.scene.edge_length_loops.direction='ANGLE'
# panel with a fake layout
class Fake:
    def __getattr__(s,n): return lambda *a,**k: Fake()
    def prop(s,data,name,**k): assert name in data.bl_rna.properties
    def operator(s,i,**k): m,n=i.split('.'); getattr(getattr(bpy.ops,m),n).get_rna_type()
import types
P=bpy.types.VIEW3D_PT_edge_length_loops; assert P.bl_category=="Edit"
bpy.context.object.scale=(.5,)*3; bpy.context.view_layer.update()
bpy.ops.object.mode_set(mode='EDIT')
P.draw(types.SimpleNamespace(layout=Fake()),bpy.context); print('ok panel')
bpy.ops.object.mode_set(mode='OBJECT')
print(bpy.ops.preferences.addon_disable(module='bl_ext.user_default.edge_length_loops')); assert not hasattr(bpy.types.Scene,'edge_length_loops')
