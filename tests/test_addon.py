"""Testa o addon a partir de um zip instalável.

    blender --background --factory-startup --python-exit-code 1 \\
        --python tests/test_addon.py -- edge_length_loops-1.1.0.zip

O teste instala o addon no perfil do Blender em uso. Para não mexer no seu,
aponte a variável BLENDER_USER_RESOURCES para uma pasta vazia.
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
    if err: assert msg and err in msg,(name,msg); print('ok erro:',msg)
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
run('imagem vista topo',X,[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],expect=(0,-1,0))
run('imagem vista frente',X,[Vector((p.x+s,0,-l)) for p,l,s in zip(X,D,S)],expect=(0,0,-1),L=.5)
run('eixo Z',X,[Vector((p.x+s,.1,-l)) for p,l,s in zip(X,D,S)],expect=(0,0,-1),d='Z')
run('triangulada',X,[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],expect=(0,-1,0),tri=True)
M=Matrix.LocRotScale(Vector((3,1,2)),Euler((0,0,math.pi/2)),Vector((2,3,.5)))
for m in ('LOCAL','GLOBAL'): run('rotacao+escala '+m,m=m,tops=X,bots=[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],M=M,expect=(1,0,0))
for m in ('LOCAL','GLOBAL'): run('escala 1/7.02 '+m,X,[Vector((p.x+s,-l,0)) for p,l,s in zip(X,D,S)],M=Matrix.Scale(1/7.02,4),L=1,m=m,expect=(0,-1,0))
C=[Vector((math.cos(a),math.sin(a),0)) for a in [i*math.tau/12 for i in range(12)]]
run('cilindro',C,[p*1.2+Vector((0,0,-l)) for p,l in zip(C,D)],closed=True,expect=(0,0,-1))
A=C[:7]
run('arco parede',A,[p*1.1+Vector((0,0,-l)) for p,l in zip(A,D)],expect=(0,0,-1))
run('arco plano',A,[p+Vector((.1,-3-l,0)) for p,l in zip(A,D)],expect=(0,-1,0))
B=[p+Vector((0,-1,0)) for p in X]
run('contagem',X,B,mut=range(13,20),err='mesma quantidade')
run('eixo errado',X,B,d='Z',err='eixo Z')
run('anel plano',C,[p*2 for p in C],closed=True,err='lado definido')
# seguir os edges: cada edge mantém a própria direção
bots=[Vector((p.x+s,-l,l*.3)) for p,l,s in zip(X,D,S)]
for tri in (False,True): run('seguir edges tri=%s'%tri,X,bots,d='EDGE',tri=tri)
run('seguir edges encurta',X,bots,d='EDGE',L=.5)
for m in ('LOCAL','GLOBAL'): run('seguir edges rotacao+escala '+m,X,bots,M=M,d='EDGE',m=m)
run('seguir edges cone',C,[p*1.2+Vector((0,0,-l)) for p,l in zip(C,D)],closed=True,d='EDGE')
run('seguir edges anel plano',C,[p*2 for p in C],closed=True,d='EDGE')
run('seguir edges zero',X,[X[0]]+B[1:],d='EDGE',err='comprimento zero')
# painel com layout falso
class Fake:
    def __getattr__(s,n): return lambda *a,**k: Fake()
    def prop(s,data,name,**k): assert name in data.bl_rna.properties
    def operator(s,i,**k): m,n=i.split('.'); getattr(getattr(bpy.ops,m),n).get_rna_type()
import types
P=bpy.types.VIEW3D_PT_edge_length_loops; assert P.bl_category=="Edit"
bpy.context.object.scale=(.5,)*3; bpy.context.view_layer.update()
bpy.ops.object.mode_set(mode='EDIT')
P.draw(types.SimpleNamespace(layout=Fake()),bpy.context); print('ok painel')
bpy.ops.object.mode_set(mode='OBJECT')
print(bpy.ops.preferences.addon_disable(module='bl_ext.user_default.edge_length_loops')); assert not hasattr(bpy.types.Scene,'edge_length_loops')
