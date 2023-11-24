from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.functions_output \
    import get_set_output_content, content_list, selected_objects
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None


def no_present_log(name):
    return "There is no {name} present in the set output.".format(name=name)


def decorator(function):
    @wraps(function)  # essential to conserve the doc
    def check_input(set_list, option=""):
        output_content = get_set_output_content(set_list, option)
        if output_content.state == State.ERROR:
            return output_content
        else:
            return make_log(function(set_list))

    return check_input


@decorator
def triangle_fnc(set_list):
    """ Check for any triangles on the objects.
    """
    triangle_set = []
    obj_in_set = content_list(selected_objects(set_list))

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) == 3:
                triangle_set.append(face)

    return {
        "list of result": triangle_set,
        "valid log": no_present_log("triangle"),
        "type of error": State.WARNING
    }


@decorator
def ngon_fnc(set_list):
    """Check for any faces that have more than 4 vertices on the objects.
    """
    ngon_set = []
    obj_in_set = content_list(selected_objects(set_list))

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) > 4:
                ngon_set.append(face)

    return {
        "list of result": ngon_set,
        "valid log": no_present_log("n_gon"),
        "type of error": State.WARNING
    }


@decorator
def stars_fnc(set_list):
    """Check for any vertices that are connected to at least 5 edges on the objects.
    """
    stars_set = []
    obj_in_set = content_list(selected_objects(set_list))

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            vertex = "{}.vtx[{}]".format(mesh, i)
            cmds.select(vertex)
            if (len(pm.polyInfo(ve=True)[0].split()) - 2) > 5:
                stars_set.append(vertex)

    return {
        "list of result": stars_set,
        "valid log": no_present_log("star"),
        "type of error": State.WARNING
    }


@decorator
def intermediate_shape_fnc(set_list):
    """ Check for any intermediate shapes.
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list))

    for item in obj_in_set:
        attr = item + ".intermediateObject"
        if pm.getAttr(attr):
            if ":" not in item:
                result.append(item)

    return {
        "list of result": result,
        "valid log": no_present_log("intermediate shape"),
        "type of error": State.WARNING
    }


def fix_intermediate_shape(result):
    """
    Fix intermediate shape to delete them
    """
    cmds.delete(result.found_items)


@decorator
def ghost_shapes_fnc(set_list):
    """
    Check for shape nodes that doesn't have any connections.
    """
    ghost_shapes_list = []
    obj_in_set = content_list(selected_objects(set_list), mode="transforms")
    sanity_check_sets = []
    if len(cmds.ls(set_list.root_set_name)) > 0:
        sanity_check_sets = cmds.sets(set_list.root_set_name, q=True)

    for obj in obj_in_set:
        shapes = cmds.listRelatives(obj, shapes=True, path=True)
        for shape in shapes:
            shapes_connections = cmds.listConnections(shape)
            if not shapes_connections:
                ghost_shapes_list.append(shape)
            else:
                # Test if the only connexions are with sanity_check sets
                if len(that_is_only_in_list1(shapes_connections, sanity_check_sets)) == 0:
                    ghost_shapes_list.append(shape)

    return {
        "list of result": ghost_shapes_list,
        "valid log": no_present_log("ghost shape"),
        "type of error": State.BLOCKING
    }


@decorator
def uvs_presence_fnc(set_list):
    """
    Check for meshes that does not have UV mapping coordinates.
    """
    mesh_without_uv_list = []
    obj_in_set = content_list(selected_objects(set_list))

    for shape in obj_in_set:
        has_uv = cmds.polyEvaluate(shape, uvShell=True)
        if has_uv == 0:
            mesh_without_uv_list.append(shape)

    message = "All the meshes present in the set output have UV mapping coordinates."
    return {
        "list of result": mesh_without_uv_list,
        "valid log": message,
        "type of error": State.BLOCKING
    }


@decorator
def uvs_cross_udim_fnc(set_list):
    """
    Check for objects that have UV mapping coordinates not in UDIM bounds.

    source: https://gist.github.com/SEVEZ/3fb1c14a0dd5d48d8bdcfd6e45ed07ee
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list))

    for mesh in obj_in_set:
        sel_list = om.MSelectionList()
        sel_list.add(mesh)
        sel_list_iter = om.MItSelectionList(sel_list, om.MFn.kMesh)
        path_to_shape = om.MDagPath()
        sel_list_iter.getDagPath(path_to_shape)
        mesh_node = path_to_shape.fullPathName()
        uv_sets = cmds.polyUVSet(mesh_node, query=True, allUVSets=True)
        for uvset in uv_sets:
            shape = om.MFnMesh(path_to_shape)
            shells = om.MScriptUtil()
            shells.createFromInt(0)
            # variables
            nb_uv_shells = shells.asUintPtr()
            u_array = om.MFloatArray()
            v_array = om.MFloatArray()
            uv_shell_ids = om.MIntArray()
            # fill variables
            shape.getUVs(u_array, v_array, uvset)
            shape.getUvShellsIds(uv_shell_ids, nb_uv_shells, uvset)
            # sort indexes by shell
            shells = {}
            for index, n in enumerate(uv_shell_ids):
                if n in shells:
                    shells[n].append(index)
                else:
                    shells[n] = [index]
            # check on one shell u and v
            for n in shells:
                for index in shells[n]:
                    if u_array[index] < 0. or u_array[index] > 10. or v_array[index] < 0.:
                        result.append(mesh)
                        break
                    else:
                        if int(u_array[index]) is not int(u_array[0]) \
                                or int(v_array[index]) is not int(v_array[0]):
                            result.append(mesh)
                            break
    result_unique = []
    [result_unique.append(path) for path in result if path not in result_unique]

    message = "All objects present in the set output have UV mapping coordinates in UDIM bounds."
    return {
        "list of result": result_unique,
        "valid log": message,
        "type of error": State.WARNING
    }


@decorator
def overlapping_uvs_fnc(set_list):
    """
    Check for objects that have UV mapping coordinates that overlap.
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list))
    # result_logger = "There is no overlapping UVs in the set output."

    for mesh in obj_in_set:
        cmds.select(mesh)
        mel.eval("SelectFacetMask;")
        mel.eval("SelectUVOverlappingComponents 1 0;")
        nb_overlapping_uv = len(cmds.ls(selection=True))
        if nb_overlapping_uv > 0:
            result.append(mesh)

    return {
        "list of result": result,
        "valid log": no_present_log("overlapping UVs"),
        "type of error": State.WARNING
    }


def pivot_point_fnc(set_list):
    """
    Check if the pivot point is in the world center.
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list), mode="transforms")

    for obj in obj_in_set:
        if obj not in list_camera():
            scale_pivot = cmds.getAttr(f'{obj}.scalePivot')
            rotate_pivot = cmds.getAttr(f'{obj}.rotatePivot')
            world_scale_pivot = cmds.xform(obj, rotatePivot=True, worldSpace=True, query=True)
            world_rotation_pivot = cmds.xform(obj, scalePivot=True, worldSpace=True, query=True)

            if (
                not all(-0.0004 <= value <= 0.0004 for value in scale_pivot[0])
                or not all(-0.0004 <= value <= 0.0004 for value in rotate_pivot[0])
                or not all(-0.0004 <= value <= 0.0004 for value in world_scale_pivot)
                or not all(-0.0004 <= value <= 0.0004 for value in world_rotation_pivot)
            ):
                result.append(obj)

    return make_log({"list of result": result, "valid log": "All pivot points are ok",
                     "type of error": State.WARNING})


def fix_pivot_point(result):
    """
    Fix pivot point : change position
    """
    # origin = (0.0, 0.0, 0.0)
    # for obj in result.found_items:
    #     # cmds.xform(obj, pivots=origin)
    #     cmds.move(0, 0, 0, f'{obj}.scalePivot', f'{obj}.rotatePivot')
    #     cmds.makeIdentity(apply=True)
    #     cmds.deformer(type='ffd')
    #     cmds.delete(constructionHistory=True)


def meshes_history_fnc(set_list):
    """
    Check if meshes history are clean.
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list), mode="transforms")

    for obj in obj_in_set:
        counter = 0
        history_list = cmds.listHistory(obj, interestLevel=2)

        if len(history_list) > 1:
            for item in history_list:
                if cmds.nodeType(item) != "shadingEngine":
                    counter += 1

        if counter > 1:
            result.append(obj)

    return make_log({"list of result": result, "valid log": "All meshes history are clean",
                     "type of error": State.WARNING})


@decorator
def number_of_uv_sets_fnc(set_list):
    """
    Check each mesh has only one UV set.
    """
    mesh_with_more_than_one_uv_list = []
    obj_in_set = content_list(selected_objects(set_list))

    for shape in obj_in_set:
        indices = cmds.polyUVSet(shape, query=True, allUVSetsIndices=True)
        if len(indices) != 1:
            mesh_with_more_than_one_uv_list.append(shape)

    message = "All the meshes present in the set output have only one UV."
    return {
        "list of result": mesh_with_more_than_one_uv_list,
        "valid log": message,
        "type of error": State.WARNING
    }


def name_of_uv_sets_fnc(set_list):
    """
    Check each mesh has only one UV set named map1.
    """
    mesh_with_more_than_one_uv_list = []
    obj_in_set = content_list(selected_objects(set_list))

    if number_of_uv_sets_fnc(set_list).state != State.VALID:
        return SanityCheckResult(State.ERROR, "Some mesh have more than one UV Set.", [])

    for shape in obj_in_set:
        indices = cmds.polyUVSet(shape, query=True, allUVSetsIndices=True)
        if len(indices) == 1:
            name = cmds.getAttr(shape + ".uvSet[0].uvSetName")
            if name != "map1":
                mesh_with_more_than_one_uv_list.append(shape)

    len_set = len(mesh_with_more_than_one_uv_list)
    if len_set == 0:
        message = "All the meshes present in the set output have an UV set named map1."
        return SanityCheckResult(State.VALID, message, [])
    else:
        message = "There {is_are} {len} problematic element{s} :".format(
            is_are="are" if len_set > 1 else "is",
            len=len_set,
            s="s" if len_set > 1 else ""
        )
        return SanityCheckResult(State.WARNING, message, mesh_with_more_than_one_uv_list)


def fix_name_of_uv_sets(result):
    """
    Check each mesh has only one UV set named map1.
    """
    for obj in result.found_items:
        name = cmds.getAttr(obj + ".uvSet[0].uvSetName")
        cmds.polyUVSet(rename=True, newUVSet='map1', uvSet=name)
