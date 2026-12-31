# SPDX-License-Identifier: GPL-3.0-or-later
"""Define de uma vez o comprimento de todos os edges que ligam dois loops.

O loop inicial fica parado; cada vértice do outro loop vai para a distância
pedida do vértice inicial ao qual está ligado, em linha reta (todos os edges
paralelos) ou seguindo a direção que o próprio edge já tem.
"""

import bmesh
import bpy
from bpy.props import EnumProperty, FloatProperty, PointerProperty
from mathutils import Vector

# Camada do mesh que guarda a marcação. Fica no próprio mesh (e não como lista
# de índices) para continuar certa após undo ou mudanças na topologia.
START_LAYER = "edge_length_loops_start"

DIRECTIONS = (
    ("AUTO", "Automática", "Perpendicular ao loop inicial, no sentido do outro loop"),
    ("EDGE", "Seguir os edges", "Cada vértice continua na direção que o edge dele já tem, mantendo a inclinação"),
    ("X", "X", "Eixo X global, no sentido do outro loop"),
    ("Y", "Y", "Eixo Y global, no sentido do outro loop"),
    ("Z", "Z", "Eixo Z global, no sentido do outro loop"),
)
MEASURES = (
    ("LOCAL", "Local", "Igual ao Edge Length do Blender com N > Item em Local (ignora a escala do objeto)"),
    ("GLOBAL", "Global", "Tamanho real na cena, igual ao Edge Length com N > Item em Global"),
)
AXES = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}


class LoopError(Exception):
    """Problema na seleção, com mensagem para mostrar ao usuário."""


def length_property():
    return FloatProperty(
        name="Length",
        description="Comprimento de cada edge entre os dois loops",
        default=2.0,
        min=0.0001,
        soft_max=100.0,
        precision=4,
        subtype="DISTANCE",
        unit="LENGTH",
    )


def direction_property():
    return EnumProperty(
        name="Direção",
        description="Para que lado o outro loop se move",
        items=DIRECTIONS,
        default="AUTO",
    )


def measure_property():
    return EnumProperty(
        name="Medida",
        description="Como medir o Length quando o objeto tem escala diferente de 1",
        items=MEASURES,
        default="LOCAL",
    )


def pair_vertices(start, end):
    """Devolve [(vértice inicial, vértice do outro loop)] ligados por um edge."""
    if len(start) != len(end):
        raise LoopError(
            f"Os loops precisam ter a mesma quantidade de vértices "
            f"(início: {len(start)}, selecionado: {len(end)})"
        )
    start_set = set(start)
    options = {
        v: {e.other_vert(v) for e in v.link_edges} & start_set for v in end
    }
    if not all(options.values()):
        raise LoopError(
            "Há vértices sem edge direto até o loop inicial. "
            "Selecione o loop vizinho ao inicial"
        )
    # Numa faixa triangulada as diagonais dão mais de uma opção: resolve
    # primeiro quem só tem uma e elimina essa opção dos demais.
    users = {}
    for v, tops in options.items():
        for top in tops:
            users.setdefault(top, []).append(v)
    ready = [v for v in end if len(options[v]) == 1]
    pairs = {}
    while ready:
        v = ready.pop()
        if v in pairs:
            continue
        if not options[v]:
            raise LoopError("Dois vértices estão ligados ao mesmo vértice inicial")
        top = next(iter(options[v]))
        pairs[v] = top
        for other in users[top]:
            if other is not v and other not in pairs:
                options[other].discard(top)
                if len(options[other]) <= 1:
                    ready.append(other)
    if len(pairs) != len(end):
        raise LoopError(
            "Há vértices ligados a mais de um vértice inicial (diagonais). "
            "Não dá para saber qual edge ajustar"
        )
    return [(top, v) for v, top in pairs.items()]


def auto_direction(tops, mean):
    """Direção perpendicular ao loop inicial, apontando para o outro loop."""
    center = sum(tops, Vector()) / len(tops)
    spokes = [p - center for p in tops]
    far = max(spokes, key=lambda s: s.length_squared)
    size = far.length
    fallback = max(AXES.values(), key=lambda a: abs(mean.dot(a)))
    if size < 1e-9:
        return fallback
    line = far / size

    # Loop reto: remove da média a parte que corre ao longo dele.
    if all((s - line * s.dot(line)).length < size * 1e-3 for s in spokes):
        across = mean - line * mean.dot(line)
        return across if across.length > mean.length * 1e-3 else fallback

    # Loop plano (anel, arco): usa a normal, se o outro loop está desse lado.
    side = max((line.cross(s) for s in spokes), key=lambda c: c.length_squared)
    normal = side.normalized()
    if all(abs(s.dot(normal)) < size * 1e-3 for s in spokes):
        if abs(mean.dot(normal)) > mean.length * 0.5:
            return normal
    return fallback


def find_direction(mode, tops, ends):
    mean = sum((b - a for a, b in zip(tops, ends)), Vector()) / len(tops)
    spread = max((b - a).length for a, b in zip(tops, ends))
    if mean.length <= spread * 1e-3:
        raise LoopError(
            "O outro loop não está de um lado definido do inicial. "
            "Use a direção Seguir os edges"
        )
    direction = auto_direction(tops, mean) if mode == "AUTO" else AXES[mode].copy()
    side = mean.dot(direction.normalized())
    if abs(side) <= mean.length * 1e-3:
        raise LoopError(f"Os loops não estão separados no eixo {mode}. Escolha outra direção")
    return direction.normalized() * (1 if side > 0 else -1)


def straight_steps(matrix, pairs, length, mode, measure):
    """Mesmo deslocamento para todos: os edges ficam retos e paralelos."""
    tops = [matrix @ top.co for top, _ in pairs]
    direction = find_direction(mode, tops, [matrix @ v.co for _, v in pairs])
    # A direção é reta na cena; o comprimento é medido no espaço escolhido.
    step = matrix.to_3x3().inverted() @ direction
    if measure == "LOCAL":
        step.normalize()
    return [step * length] * len(pairs)


def edge_steps(matrix, pairs, length, measure):
    """Um deslocamento por vértice, na direção que o edge dele já tem."""
    to_scene = matrix.to_3x3()
    steps = []
    for top, v in pairs:
        edge = v.co - top.co
        size = (edge if measure == "LOCAL" else to_scene @ edge).length
        if size < 1e-7:
            raise LoopError(
                "Há edges com comprimento zero, sem direção para seguir. "
                "Escolha outra direção"
            )
        steps.append(edge * (length / size))
    return steps


def set_lengths(bm, matrix, length, mode, measure):
    """Move o loop selecionado. Devolve quantos edges foram ajustados."""
    layer = bm.verts.layers.int.get(START_LAYER)
    start = [v for v in bm.verts if v[layer]] if layer else []
    if not start:
        raise LoopError("Defina o loop inicial primeiro")
    end = [v for v in bm.verts if v.select and not v[layer]]
    if not end:
        raise LoopError("Selecione o loop que será ajustado")
    if abs(matrix.determinant()) < 1e-12:
        raise LoopError("O objeto tem escala zero em algum eixo")

    pairs = pair_vertices(start, end)
    if mode == "EDGE":
        steps = edge_steps(matrix, pairs, length, measure)
    else:
        steps = straight_steps(matrix, pairs, length, mode, measure)
    for (top, v), step in zip(pairs, steps):
        v.co = top.co + step
    return len(pairs)


class EditMeshOperator:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "EDIT_MESH" and context.edit_object is not None


class MESH_OT_edge_length_mark_start(EditMeshOperator, bpy.types.Operator):
    bl_idname = "mesh.edge_length_mark_start"
    bl_label = "Definir início"
    bl_description = "Marca os vértices selecionados como loop inicial (não se move)"

    def execute(self, context):
        mesh = context.edit_object.data
        bm = bmesh.from_edit_mesh(mesh)
        if not any(v.select for v in bm.verts):
            self.report({"ERROR"}, "Selecione o loop inicial")
            return {"CANCELLED"}
        layer = bm.verts.layers.int.get(START_LAYER) or bm.verts.layers.int.new(START_LAYER)
        count = 0
        for v in bm.verts:
            v[layer] = int(v.select)
            count += v.select
        bmesh.update_edit_mesh(mesh, loop_triangles=False, destructive=False)
        self.report({"INFO"}, f"Loop inicial definido: {count} vértices")
        return {"FINISHED"}


class MESH_OT_edge_length_show_start(EditMeshOperator, bpy.types.Operator):
    bl_idname = "mesh.edge_length_show_start"
    bl_label = "Mostrar início"
    bl_description = "Seleciona o loop marcado como inicial"

    def execute(self, context):
        mesh = context.edit_object.data
        bm = bmesh.from_edit_mesh(mesh)
        layer = bm.verts.layers.int.get(START_LAYER)
        if not layer:
            self.report({"ERROR"}, "Nenhum loop inicial definido")
            return {"CANCELLED"}
        for elements in (bm.faces, bm.edges, bm.verts):
            for element in elements:
                element.select = False
        for v in bm.verts:
            if v[layer] and not v.hide:
                v.select = True
        for e in bm.edges:
            if not e.hide and all(v.select for v in e.verts):
                e.select = True
        bmesh.update_edit_mesh(mesh, loop_triangles=False, destructive=False)
        return {"FINISHED"}


class MESH_OT_edge_length_apply(EditMeshOperator, bpy.types.Operator):
    bl_idname = "mesh.edge_length_apply"
    bl_label = "Aplicar Length"
    bl_description = "Ajusta o loop selecionado para que todos os edges até o início tenham o Length"

    length: length_property()
    direction: direction_property()
    measure: measure_property()

    def invoke(self, context, event):
        settings = context.scene.edge_length_loops
        self.length = settings.length
        self.direction = settings.direction
        self.measure = settings.measure
        return self.execute(context)

    def execute(self, context):
        obj = context.edit_object
        bm = bmesh.from_edit_mesh(obj.data)
        try:
            count = set_lengths(
                bm, obj.matrix_world, self.length, self.direction, self.measure
            )
        except LoopError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        bm.normal_update()
        bmesh.update_edit_mesh(obj.data, destructive=False)
        self.report({"INFO"}, f"{count} edges ajustados")
        return {"FINISHED"}


class VIEW3D_PT_edge_length_loops(bpy.types.Panel):
    bl_label = "Comprimento entre Loops"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Edit"
    bl_context = "mesh_edit"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.edge_length_loops
        obj = context.edit_object
        bm = bmesh.from_edit_mesh(obj.data)
        marked = bm.verts.layers.int.get(START_LAYER) is not None

        col = layout.column(align=True)
        col.label(text="1. Selecione o loop de cima")
        col.operator("mesh.edge_length_mark_start", icon="PINNED")
        row = col.row(align=True)
        row.enabled = marked
        row.operator("mesh.edge_length_show_start", icon="RESTRICT_SELECT_OFF")

        col = layout.column(align=True)
        col.enabled = marked
        col.label(text="2. Selecione o loop de baixo")
        col.prop(settings, "length")
        col.prop(settings, "direction", text="")
        # Com escala 1 as duas medidas são iguais.
        if any(abs(s - 1) > 1e-5 for s in obj.matrix_world.to_scale()):
            col.label(text="Objeto com escala: medir em", icon="INFO")
            col.row(align=True).prop(settings, "measure", expand=True)
        col.operator("mesh.edge_length_apply", icon="CHECKMARK")


class EdgeLengthLoopsSettings(bpy.types.PropertyGroup):
    length: length_property()
    direction: direction_property()
    measure: measure_property()


CLASSES = (
    EdgeLengthLoopsSettings,
    MESH_OT_edge_length_mark_start,
    MESH_OT_edge_length_show_start,
    MESH_OT_edge_length_apply,
    VIEW3D_PT_edge_length_loops,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.edge_length_loops = PointerProperty(type=EdgeLengthLoopsSettings)


def unregister():
    del bpy.types.Scene.edge_length_loops
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
