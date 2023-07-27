#     ghost_shapes_fnc,
#     mesh_without_uv_fnc,
#     check_uv_bounds_fnc,
#     overlapping_uv_fnc,
from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import get_set_output_content
from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State, display_list

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None


def decorator(function):
    option = ""
    if function.__name__ == "ghost_shapes_fnc":
        option = "shape"

    @wraps(function)  # essential to conserve the doc
    def check_input(set_list, obj_in_set):
        output_content = get_set_output_content(set_list)
        if output_content[0] == State.ERROR:
            result = output_content
        else:
            outcome = function(set_list, output_content[1])
            result = make_log(set_list, outcome[0], outcome[1], outcome[2], outcome[3])
        return result

    def make_log(set_list, result_list, name, name_set, state, show_list=False):
        """
        Format the log message
        :param set_list: SetList
        :param result_list: list of element retrieve by the function
        :param name: name of element retrieve by the function
        :param name_set: name for the set in maya
        :param state: define if it will blocking/warning with a State
        :param show_list: if the list will display
        :return: the state and the message
        :rtype: [State, str]
        """
        option = "."
        # if show_list:
        #     option = ":\n {list}".format(list=display_list(result_list))

        len_set = len(result_list)
        if len_set == 0:
            return [State.VALID, "There is no {name} present in the set output.".format(name=name)]
        else:
            if set_list.add_a_set(name_set, result_list):
                return [state, "Check the '{set}' selection set.\n\n" +
                        "There {is_are} {len} {name}{s} in the set output".format(
                            set=name_set,
                            is_are="are" if len_set > 1 else "is",
                            len=len_set,
                            name=name,
                            s="s" if len_set > 1 else ""
                        ) + option]
            else:
                return [State.ERROR, "Set was not created."]

    return check_input


@decorator
def triangle_fnc(set_list, obj_in_set):
    """
    Check all faces of a mesh and add in set which are triangles.
    """
    triangle_set = []

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) == 3:
                triangle_set.append(face)

    return [triangle_set, "triangle", "check_triangle", State.WARNING]


@decorator
def ngon_fnc(set_list, obj_in_set):
    """
    Check all faces of a mesh and add in set which are ngons (more than 4 edges).
    """
    ngon_set = []

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) > 4:
                ngon_set.append(face)

    return [ngon_set, "n_gon", "check_ngon", State.WARNING, False]


@decorator
def stars_fnc(set_list, obj_in_set):
    """
    List of all vertices bind to at least 5 edges.
    """
    stars_set = []

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            vertex = "{}.vtx[{}]".format(mesh, i)
            cmds.select(vertex)
            if (len(pm.polyInfo(ve=True)[0].split()) - 2) > 5:
                stars_set.append(vertex)

    return [stars_set, "star", "check_star", State.WARNING, False]


@decorator
def intermediate_shape_fnc(set_list, obj_in_set):
    """
    Check existence of intermediate shape.
    """
    result = []

    for item in obj_in_set:
        attr = item + ".intermediateObject"
        if pm.getAttr(attr):
            result.append(item)

    return [result, "intermediate shape", "check_intermediate_shape", State.WARNING, True]


@decorator
def ghost_shapes_fnc(set_list, obj_in_set):
    """
    Check for shape nodes that doesn't have any connections.
    """
    name = "check_ghost_shape"
    ghost_shapes_list = []

    set_list.delete_set(name)

    for obj in obj_in_set:
        shapes = cmds.listRelatives(obj, shapes=True, path=True)
        if shapes:
            for shape in shapes:
                shapes_connections = cmds.listConnections(shape)
                has_sanity_set = False
                if len(shapes_connections) == 1 and shapes_connections[0].find("check_") is not -1:
                    has_sanity_set = True

                if not shapes_connections or has_sanity_set:
                    ghost_shapes_list.append(shape)

    return [ghost_shapes_list, "ghost shape", name, State.BLOCKING, True]
