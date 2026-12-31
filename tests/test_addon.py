"""Test the add-on from an installable zip.

    blender --background --factory-startup --python-exit-code 1 \\
        --python tests/test_addon.py -- edge_length_loops-1.2.0.zip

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
# angle: applied twice, to make sure it does not add up
def angle(name,tops,bots,g,want,closed=False,M=Matrix(),m='LOCAL',tri=False,L=2):
    o=run(name+' base',tops,bots,M=M,closed=closed,tri=tri,L=L,d='EDGE',m=m)
    n=len(tops); me=o.data
    for i in range(n): me.vertices[n+i].co=bots[i]
    bpy.ops.object.mode_set(mode='EDIT')
    for attempt in range(2):
        bm=bmesh.from_edit_mesh(me)
        for v in bm.verts: v.select=v.index>=n
        bm.select_flush(True)
        assert bpy.ops.mesh.edge_length_apply(length=L,direction='ANGLE',angle=math.radians(g),measure=m)=={'FINISHED'}
        bm=bmesh.from_edit_mesh(me); bm.verts.ensure_lookup_table()
        for i in range(n):
            a,b=bm.verts[i].co,bm.verts[n+i].co
            assert (a-Vector(tops[i])).length<1e-5
            e=M@b-M@a; got=e.length if m=='GLOBAL' else (b-a).length
            assert abs(got-L)<1e-4,(name,attempt,i,got)
            w=want(i) if callable(want) else Vector(want)
            assert (e.normalized()-w).length<2e-3,(name,attempt,i,e.normalized(),w)
    bpy.ops.object.mode_set(mode='OBJECT'); print('ok',name)
flat=[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)]
sn=lambda g: math.sin(math.radians(g)); cs=lambda g: math.cos(math.radians(g))
for g in (0,30,-45,80): angle('angle strip %d'%g,X,flat,g,(sn(g),-cs(g),0))
angle('angle reversed order',X[::-1],flat[::-1],30,(.5,-cs(30),0))
angle('angle triangulated',X,flat,30,(.5,-cs(30),0),tri=True)
angle('angle front',X,[Vector((p.x,0,p.y)) for p in flat],30,(.5,0,-cs(30)))
for m in ('LOCAL','GLOBAL'): angle('angle rotation+scale '+m,X,flat,30,(cs(30),.5,0),M=M,m=m)
cil=[p*1.2+Vector((0,0,-l)) for p,l in zip(C,D)]
for g in (0,30,-20): angle('angle cylinder %d'%g,C,cil,g,lambda i: C[i]*sn(g)+Vector((0,0,-cs(g))),closed=True)
angle('angle arc wall',A,[p*1.1+Vector((0,0,-l)) for p,l in zip(A,D)],70,(sn(70),0,-cs(70)))
angle('angle flat arc',A,[p+Vector((.1,-3-l,0)) for p,l in zip(A,D)],70,(sn(70),-cs(70),0),L=1)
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
