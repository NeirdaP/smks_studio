from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.common.dcc_scripts.maya import utils
from smks_studio.flow.common.dcc_scripts.maya.utils import list_set_content

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

"""
All the functions present in 'Output' category.
"""


def selected_objects(set_list, optional=False):
    """
    List all object in a specific set
    """
    if optional:
        selection = cmds.ls(set_list.optional_sets, sets=True)
    else:
        selection = cmds.ls(set_list.mandatory_sets, sets=True)
    return selection


def content_list(selection, mode="shapes"):
    """
    Return the shape (or transform) in a specific set
    """
    shapes = utils.get_shapes(utils.list_set_content(selection))
    if mode == "transforms":
        return utils.get_shapes_transforms(shapes)
    else:
        return shapes


def get_set_output_content(set_list, mode="shapes", optional=False):
    """
    Return all the objects or shapes that are present in the mandatory set output.
    Args:
        SetList set_list:
        str mode: transforms or shapes
        bool optional: if true set optional is use
    Return:
        [State, error_msg or list]
    """
    list_items = content_list(selected_objects(set_list, optional), mode)

    if list_items:
        return SanityCheckResult(State.VALID, "", list_items)
    else:
        return SanityCheckResult(State.ERROR, "Set output is empty", [])


def sets_output_fnc(set_list):
    """
    Check for existing sets output.
    """
    set_output_name = set_list.mandatory_sets[0]
    set_output = cmds.ls(set_output_name)

    if set_output:
        message = "Set output '{set}' exists.".format(set=str(set_output_name).strip("[]'"))
        return SanityCheckResult(State.VALID, message, [])
    else:
        message = "Set output '{set}' doesn't exists.".format(set=str(set_output_name).strip("[]'"))
        if set_list.is_compound_asset:
            return SanityCheckResult(State.WARNING, message, [])
        else:
            return SanityCheckResult(State.BLOCKING, message, [])


def sets_output_content_fnc(set_list):
    """
    Check that the existing set output have content.
    """
    set_output_name = set_list.mandatory_sets
    set_output = cmds.ls(set_output_name, sets=True)
    sets_obj = None
    at_least_one_mesh = False

    if set_output:
        for selection_set in set_output:
            sets_obj = selection_set
            obj_in_set = cmds.listRelatives(selection_set, allDescendents=True, path=True)
            if obj_in_set:
                for obj in obj_in_set:
                    if is_a_mesh(obj):
                        at_least_one_mesh = True
                        break

        set_size = cmds.sets(sets_obj, query=True, size=True)

        if set_size >= 1:
            if at_least_one_mesh:
                message = "Set output contain at least one object of type 'mesh'."
                return SanityCheckResult(State.VALID, message, [])
            else:
                message = "No object of type 'mesh' was found in the set output."
                return SanityCheckResult(State.WARNING, message, [])
        else:
            return SanityCheckResult(State.BLOCKING, "{} set output is empty.".format(sets_obj), [])
    else:
        return SanityCheckResult(State.ERROR, "None set output find.", [])


def bake_output_content_fnc(set_list):
    """
    Check that the bake output have no joint.
    """
    bake_output = cmds.ls(set_list.mandatory_sets, sets=True)
    joint_list = cmds.ls(type="joint")
    joint_set = []

    if bake_output:
        for selection_set in bake_output:
            obj_in_set = cmds.sets(selection_set, q=True)
            if obj_in_set:
                obj_relative_in_set = cmds.listRelatives(obj_in_set, allDescendents=True, path=True)
                obj_in_set = obj_in_set + (obj_relative_in_set or [])
                for obj in obj_in_set:
                    if obj in joint_list:
                        joint_set.append(obj)

        set_size = len(joint_set)
        if set_size == 0:
            return SanityCheckResult(State.VALID, "Bake output contains 0 joint.", [])

        else:
            return SanityCheckResult(State.WARNING,
                                     "Check the 'joint_in_bake_output' selection set.\n\n"
                                     "There {is_are} {joint} joint{s} in the bake output.".format(
                                         is_are="are" if set_size > 1 else "is",
                                         joint=set_size,
                                         s="s" if set_size > 1 else ""
                                     ), joint_set)
    else:
        return SanityCheckResult(State.ERROR, "None bake output find.", [])


def rendering_mesh_fnc(set_list):
    """
    check that all the rendering meshes are in the right place
    """
    valid_log = "All rendering mesh are good."
    all_geometry = cmds.ls(geometry=True, long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    result = []
    for name in all_geometry:
        if name in all_obj_in_bake_output:
            if not name.endswith("_mshShape"):
                result.append(name)
        else:
            if name.endswith("_mshShape"):
                result.append(name)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})


def other_mesh_fnc(set_list):
    """
    check that all the no rendering meshes are in the right place
    """
    valid_log = "No rendering mesh in bake output."
    all_geometry = cmds.ls(geometry=True, long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    result = []
    for name in all_obj_in_bake_output:
        if name in all_geometry and name.endswith("_geoShape"):
            result.append(name)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})


def item_suffix_fnc(set_list):
    """
    Check that all objects are correctly named (using the '_msh' or '_grp' suffix).
    """
    result = []
    valid_log = "All mesh have good name."
    all_geometry = cmds.ls(geometry=True, long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    utils_elements = intersection(all_geometry, all_obj_in_bake_output)
    for item in utils_elements:
        if not item.endswith("_grpShape") and not item.endswith("_mshShape"):
            result.append(item)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})
