# SPDX-License-Identifier: GPL-3.0-or-later
"""Set the length of all edges connecting two loops at once.

The start loop stays in place. Each vertex of the other loop moves to the
requested distance from the start vertex it is connected to: straight (all
edges parallel), tilted by an angle, or along the direction its edge already has.
"""

from math import cos, radians, sin

import bmesh
import bpy
from bpy.props import EnumProperty, FloatProperty, PointerProperty
from mathutils import Vector

# Mesh layer that stores the mark. It lives in the mesh itself (not as a list of
# indices) so it stays correct after undo or topology changes.
START_LAYER = "edge_length_loops_start"

# The number identifies the option in saved .blend files: do not change it.
DIRECTIONS = (
    ("AUTO", "Automatic", "Perpendicular to the start loop, towards the other loop", "NONE", 0),
    ("EDGE", "Follow Edges", "Each vertex keeps the direction its edge already has, preserving the slant", "NONE", 4),
    ("ANGLE", "Angle", "Straight, but tilted by the chosen angle around each start vertex", "NONE", 5),
    ("X", "X", "Global X axis, towards the other loop", "NONE", 1),
    ("Y", "Y", "Global Y axis, towards the other loop", "NONE", 2),
    ("Z", "Z", "Global Z axis, towards the other loop", "NONE", 3),
)
MEASURES = (
    ("LOCAL", "Local", "Same as Blender's Edge Length with N > Item set to Local (ignores object scale)"),
    ("GLOBAL", "Global", "Actual size in the scene, same as Edge Length with N > Item set to Global"),
)
AXES = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}


class LoopError(Exception):
    """Selection problem, with a message to show to the user."""


def length_property():
    return FloatProperty(
        name="Length",
        description="Length of each edge between the two loops",
        default=2.0,
        min=0.0001,
        soft_max=100.0,
        precision=4,
        subtype="DISTANCE",
        unit="LENGTH",
    )


def direction_property():
    return EnumProperty(
        name="Direction",
        description="Which way the other loop moves",
        items=DIRECTIONS,
        default="AUTO",
    )


def angle_property():
    # Up to 89°: at 90° the other loop would lie on the same line as the start loop.
    return FloatProperty(
        name="Angle",
        description=(
            "Used by the Angle direction. 0° is straight. Positive tilts towards the "
            "positive side of the axis along the loop; closed loops open outwards"
        ),
        default=0.0,
        min=radians(-89),
        max=radians(89),
        precision=2,
        step=100,
        subtype="ANGLE",
        unit="ROTATION",
    )


def measure_property():
    return EnumProperty(
        name="Measure",
        description="How to measure the Length when the object scale is not 1",
        items=MEASURES,
        default="LOCAL",
    )


def pair_vertices(start, end):
    """Return [(start vertex, other loop vertex)] connected by an edge."""
    if len(start) != len(end):
        raise LoopError(
            f"Both loops need the same number of vertices "
            f"(start: {len(start)}, selected: {len(end)})"
        )
    start_set = set(start)
    options = {
        v: {e.other_vert(v) for e in v.link_edges} & start_set for v in end
    }
    if not all(options.values()):
        raise LoopError(
            "Some vertices have no direct edge to the start loop. "
            "Select the loop next to it"
        )
    # In a triangulated strip, diagonals give more than one option: solve the
    # vertices with a single option first and remove it from the others.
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
            raise LoopError("Two vertices are connected to the same start vertex")
        top = next(iter(options[v]))
        pairs[v] = top
        for other in users[top]:
            if other is not v and other not in pairs:
                options[other].discard(top)
                if len(options[other]) <= 1:
                    ready.append(other)
    if len(pairs) != len(end):
        raise LoopError(
            "Some vertices are connected to more than one start vertex (diagonals). "
            "Cannot tell which edge to adjust"
        )
    return [(top, v) for v, top in pairs.items()]


def auto_direction(tops, mean, fallback=None):
    """Direction perpendicular to the start loop, pointing to the other loop."""
    center = sum(tops, Vector()) / len(tops)
    spokes = [p - center for p in tops]
    far = max(spokes, key=lambda s: s.length_squared)
    size = far.length
    fallback = fallback or max(AXES.values(), key=lambda a: abs(mean.dot(a)))
    if size < 1e-9:
        return fallback
    line = far / size

    # Straight loop: remove the part of the mean that runs along it.
    if all((s - line * s.dot(line)).length < size * 1e-3 for s in spokes):
        across = mean - line * mean.dot(line)
        return across if across.length > mean.length * 1e-3 else fallback

    # Flat loop (ring, arc): use its normal if the other loop is on that side.
    side = max((line.cross(s) for s in spokes), key=lambda c: c.length_squared)
    normal = side.normalized()
    if all(abs(s.dot(normal)) < size * 1e-3 for s in spokes):
        if abs(mean.dot(normal)) > mean.length * 0.5:
            return normal
    return fallback


def mean_edge(tops, ends):
    mean = sum((b - a for a, b in zip(tops, ends)), Vector()) / len(tops)
    spread = max((b - a).length for a, b in zip(tops, ends))
    if mean.length <= spread * 1e-3:
        raise LoopError(
            "The other loop is not on a clear side of the start loop. "
            "Use the Follow Edges direction"
        )
    return mean


def find_direction(mode, tops, ends):
    mean = mean_edge(tops, ends)
    direction = auto_direction(tops, mean) if mode == "AUTO" else AXES[mode].copy()
    side = mean.dot(direction.normalized())
    if abs(side) <= mean.length * 1e-3:
        raise LoopError(f"The loops are not separated along the {mode} axis. Choose another direction")
    return direction.normalized() * (1 if side > 0 else -1)


def straight_steps(matrix, pairs, length, mode, measure):
    """Same offset for all: edges become straight and parallel."""
    tops = [matrix @ top.co for top, _ in pairs]
    direction = find_direction(mode, tops, [matrix @ v.co for _, v in pairs])
    # The direction is straight in the scene; the length uses the chosen space.
    step = matrix.to_3x3().inverted() @ direction
    if measure == "LOCAL":
        step.normalize()
    return [step * length] * len(pairs)


def edge_steps(matrix, pairs, length, measure):
    """One offset per vertex, in the direction its edge already has."""
    to_scene = matrix.to_3x3()
    steps = []
    for top, v in pairs:
        edge = v.co - top.co
        size = (edge if measure == "LOCAL" else to_scene @ edge).length
        if size < 1e-7:
            raise LoopError(
                "Some edges have zero length, so there is no direction to follow. "
                "Choose another direction"
            )
        steps.append(edge * (length / size))
    return steps


def loop_ends(pairs):
    """Ends of the start loop, as positions in pairs. Empty if it is closed."""
    start = {top for top, _ in pairs}
    links = [sum(e.other_vert(top) in start for e in top.link_edges) for top, _ in pairs]
    ends = [i for i, count in enumerate(links) if count < 2]
    if len(ends) not in (0, 2):
        raise LoopError("The Angle direction needs a continuous start loop")
    return ends


def angle_steps(matrix, pairs, length, angle, measure):
    """Straight edges tilted by the angle, rotating around the start vertex."""
    tops = [matrix @ top.co for top, _ in pairs]
    mean = mean_edge(tops, [matrix @ v.co for _, v in pairs])
    ends = loop_ends(pairs)
    if ends:
        # Open loop: all edges tilt together, along the line between its ends.
        # Removing that part from the mean keeps 0° independent of the current
        # tilt, so applying again does not add up the angles.
        along = (tops[ends[1]] - tops[ends[0]]).normalized()
        if max(along, key=abs) < 0:
            along.negate()
        across = mean - along * mean.dot(along)
        if across.length <= mean.length * 1e-3:
            raise LoopError("The other loop is on the same line as the start loop, so the angle is undefined")
        direction = auto_direction(tops, across, across).normalized()
        if direction.dot(across) < 0:
            direction.negate()
        sides = [along] * len(pairs)
    else:
        # Closed loop: each vertex tilts away from the center.
        direction = find_direction("AUTO", tops, [matrix @ v.co for _, v in pairs])
        center = sum(tops, Vector()) / len(tops)
        sides = []
        for top in tops:
            spoke = top - center
            side = spoke - direction * spoke.dot(direction)
            if side.length <= spoke.length * 1e-3:
                raise LoopError("Cannot tell which way to tilt this loop")
            sides.append(side.normalized())

    to_local = matrix.to_3x3().inverted()
    steps = []
    for side in sides:
        step = to_local @ (direction * cos(angle) + side * sin(angle))
        if measure == "LOCAL":
            step.normalize()
        steps.append(step * length)
    return steps


def set_lengths(bm, matrix, length, mode, measure, angle=0.0):
    """Move the selected loop. Return how many edges were adjusted."""
    layer = bm.verts.layers.int.get(START_LAYER)
    start = [v for v in bm.verts if v[layer]] if layer else []
    if not start:
        raise LoopError("Set the start loop first")
    end = [v for v in bm.verts if v.select and not v[layer]]
    if not end:
        raise LoopError("Select the loop to adjust")
    if abs(matrix.determinant()) < 1e-12:
        raise LoopError("The object has zero scale on some axis")

    pairs = pair_vertices(start, end)
    if mode == "EDGE":
        steps = edge_steps(matrix, pairs, length, measure)
    elif mode == "ANGLE":
        steps = angle_steps(matrix, pairs, length, angle, measure)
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
    bl_label = "Set Start"
    bl_description = "Mark the selected vertices as the start loop (it does not move)"

    def execute(self, context):
        mesh = context.edit_object.data
        bm = bmesh.from_edit_mesh(mesh)
        if not any(v.select for v in bm.verts):
            self.report({"ERROR"}, "Select the start loop")
            return {"CANCELLED"}
        layer = bm.verts.layers.int.get(START_LAYER) or bm.verts.layers.int.new(START_LAYER)
        count = 0
        for v in bm.verts:
            v[layer] = int(v.select)
            count += v.select
        bmesh.update_edit_mesh(mesh, loop_triangles=False, destructive=False)
        self.report({"INFO"}, f"Start loop set: {count} vertices")
        return {"FINISHED"}


class MESH_OT_edge_length_show_start(EditMeshOperator, bpy.types.Operator):
    bl_idname = "mesh.edge_length_show_start"
    bl_label = "Show Start"
    bl_description = "Select the loop marked as start"

    def execute(self, context):
        mesh = context.edit_object.data
        bm = bmesh.from_edit_mesh(mesh)
        layer = bm.verts.layers.int.get(START_LAYER)
        if not layer:
            self.report({"ERROR"}, "No start loop set")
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
    bl_label = "Apply Length"
    bl_description = "Adjust the selected loop so that all edges to the start loop have the Length"

    length: length_property()
    direction: direction_property()
    angle: angle_property()
    measure: measure_property()

    def invoke(self, context, event):
        settings = context.scene.edge_length_loops
        self.length = settings.length
        self.direction = settings.direction
        self.measure = settings.measure
        self.angle = settings.angle
        return self.execute(context)

    def execute(self, context):
        obj = context.edit_object
        bm = bmesh.from_edit_mesh(obj.data)
        try:
            count = set_lengths(
                bm, obj.matrix_world, self.length, self.direction, self.measure, self.angle
            )
        except LoopError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        bm.normal_update()
        bmesh.update_edit_mesh(obj.data, destructive=False)
        self.report({"INFO"}, f"{count} edges adjusted")
        return {"FINISHED"}


class VIEW3D_PT_edge_length_loops(bpy.types.Panel):
    bl_label = "Edge Length Loops"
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
        col.label(text="1. Select the top loop")
        col.operator("mesh.edge_length_mark_start", icon="PINNED")
        row = col.row(align=True)
        row.enabled = marked
        row.operator("mesh.edge_length_show_start", icon="RESTRICT_SELECT_OFF")

        col = layout.column(align=True)
        col.enabled = marked
        col.label(text="2. Select the bottom loop")
        col.prop(settings, "length")
        col.prop(settings, "direction", text="")
        if settings.direction == "ANGLE":
            col.prop(settings, "angle")
        # At scale 1 both measures are the same.
        if any(abs(s - 1) > 1e-5 for s in obj.matrix_world.to_scale()):
            col.label(text="Scaled object: measure in", icon="INFO")
            col.row(align=True).prop(settings, "measure", expand=True)
        col.operator("mesh.edge_length_apply", icon="CHECKMARK")


class EdgeLengthLoopsSettings(bpy.types.PropertyGroup):
    length: length_property()
    direction: direction_property()
    angle: angle_property()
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
