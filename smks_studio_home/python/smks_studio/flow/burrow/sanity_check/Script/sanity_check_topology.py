from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import get_set_output_content, \
    content_list, selected_objects
from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State, display_list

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
        if output_content[0] == State.ERROR:
            return output_content
        else:
            return make_log(set_list, function(set_list))

    def make_log(set_list, result_dict):
        """
        Format the log message
        :param set_list: SetList
        :param result_dict: list of elements retrieve by the function
        :return: the state and the message
        :rtype: [State, str]
        """
        result_list = result_dict["list of result"]
        option = "."
        if result_dict["show list"]:
            option = ":\n" + display_list(result_list)

        len_set = len(result_list)
        if len_set == 0:
            return [State.VALID, result_dict["valid log"]]
        else:
            if set_list.add_a_set(result_dict["name of set"], result_list):
                return [result_dict["type of error"], "Check the '{set}' selection set.\n\n" +
                        "There {is_are} {len} problematic element{s} in the set output".format(
                            set=result_dict["name of set"],
                            is_are="are" if len_set > 1 else "is",
                            len=len_set,
                            s="s" if len_set > 1 else ""
                        ) + option]
            else:
                return [State.ERROR, "Set was not created."]

    return check_input


@decorator
def triangle_fnc(set_list):
    """
    Check all faces of a mesh and add in set which are triangles.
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

    return {"list of result": triangle_set, "valid log": no_present_log("triangle"),
            "name of set": "check_triangle", "type of error": State.WARNING, "show list": False}


@decorator
def ngon_fnc(set_list):
    """
    Check all faces of a mesh and add in set which are ngons (more than 4 edges).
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

    return {"list of result": ngon_set, "valid log": no_present_log("n_gon"),
            "name of set": "check_ngon", "type of error": State.WARNING, "show list": False}


@decorator
def stars_fnc(set_list):
    """
    List of all vertices bind to at least 5 edges.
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

    return {"list of result": stars_set, "valid log": no_present_log("star"),
            "name of set": "check_star", "type of error": State.WARNING, "show list": False}


@decorator
def intermediate_shape_fnc(set_list):
    """
    Check existence of intermediate shape.
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list))

    for item in obj_in_set:
        attr = item + ".intermediateObject"
        if pm.getAttr(attr):
            result.append(item)

    return {"list of result": result, "valid log": no_present_log("intermediate shape"),
            "name of set": "check_intermediate_shape", "type of error": State.WARNING,
            "show list": True}


@decorator
def ghost_shapes_fnc(set_list):
    """
    Check for shape nodes that doesn't have any connections.
    """
    name = "check_ghost_shape"
    ghost_shapes_list = []
    obj_in_set = content_list(selected_objects(set_list), mode="transforms")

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

    return {"list of result": ghost_shapes_list, "valid log": no_present_log("ghost shape"),
            "name of set": name, "type of error": State.BLOCKING, "show list": True}


@decorator
def mesh_without_uv_fnc(set_list):
    """
    Check all mesh and return whose has not UV.
    """
    mesh_without_uv_list = []
    obj_in_set = content_list(selected_objects(set_list))

    for shape in obj_in_set:
        has_uv = cmds.polyEvaluate(shape, uvShell=True)
        if has_uv == 0:
            mesh_without_uv_list.append(shape)

    #
    return {"list of result": mesh_without_uv_list,
            "valid log": "All the meshes in the set output have UVs.",
            "name of set": "check_no_UVs", "type of error": State.BLOCKING, "show list": True}


@decorator
def check_uv_bounds_fnc(set_list):
    """
    Check if each UV are in UDIM bounds.
    source: https://gist.github.com/SEVEZ/3fb1c14a0dd5d48d8bdcfd6e45ed07ee
    """
    result = []
    obj_in_set = content_list(selected_objects(set_list))

    for mesh in obj_in_set:
        sel_list = om.MSelectionList()
        sel_list.add(mesh)
        sel_list_iter = om.MItSelectionList(sel_list, om.MFn.kMesh)
        uv_sets = cmds.polyUVSet(mesh, query=True, allUVSets=True)
        path_to_shape = om.MDagPath()
        sel_list_iter.getDagPath(path_to_shape)
        mesh_node = path_to_shape.fullPathName()
        for uvset in uv_sets:
            shape = om.MFnMesh(path_to_shape)
            shells = om.MScriptUtil()
            shells.createFromInt(0)
            # variables
            nb_uv_shells = shells.asUintPtr()
            u_array = om.MFloatArray()
            v_array = om.MFloatArray()
            uv_shell_ids = om.MIntArray()
            # instantiation
            shape.getUVs(u_array, v_array)
            shape.getUvShellsIds(uv_shell_ids, nb_uv_shells, uvset)
            # browse data
            for index, n in enumerate(uv_shell_ids):
                if u_array[index] < 0. or u_array[index] > 10. or v_array[index] < 0.:
                    result_logger = "Warning :"
                    print("UV of" + mesh + " are out of bounds.")
                    result.append(mesh)
                    break
                else:
                    if int(u_array[index]) is not int(u_array[0]) or int(v_array[index]) is not int(
                            v_array[0]):
                        print("UV of" + mesh + " are out of UDIM bounds")
                        result.append(mesh)
                        break

    return {"list of result": result,
            "valid log": "All UVs present in the set output are in UDIM bounds.",
            "name of set": "check_bad_UVs", "type of error": State.WARNING, "show list": True}


@decorator
def overlapping_uv_fnc(set_list):
    """
    Check all mesh and return whose has overlapping uv.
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

    return {"list of result": result, "valid log": no_present_log("overlapping UVs"),
            "name of set": "check_overlapping_UVs", "type of error": State.WARNING,
            "show list": True}
