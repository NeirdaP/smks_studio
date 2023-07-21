try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

from smks_studio.flow.common.dcc_scripts.maya import utils

"""
All functions use by sanity check in Output category
"""


def get_set_output_content(set_list, mode: str = "shapes", ):
    """
    Return all the objects or shapes that are present in the mandatory set output.
    Args:
        SetList set_list:
        str mode:
    Return:
        list:
    """
    selection_set = cmds.ls(set_list.mandatory_sets, sets=True)

    if selection_set:
        shapes = utils.get_shapes(utils.list_set_content(selection_set))
        if mode == "transforms":
            return utils.get_shapes_transforms(shapes)
        elif mode == "shapes":
            return shapes
    else:
        return ["Error"]


def get_optional_sets_output_content(set_list, mode: str = "shapes", ) -> list:
    """
    Return all the objects or shapes that are present in the optional set output.

    Args:
        set_list: SetList
        mode: (str) Can be either "transforms" or "shapes". Default to "shapes".
    Return:
        list
    """
    result = None
    selection_set = cmds.ls(set_list.optional_sets, sets=True)

    shapes = utils.get_shapes(utils.list_set_content(selection_set))
    transforms = utils.get_shapes_transforms(shapes)

    if selection_set:
        if mode == "transforms":
            result = transforms
        elif mode == "shapes":
            result = shapes
    else:
        result = ["Error"]

    return result


def sets_output_fnc(set_list):
    """
    Check for existing sets output.
    """
    set_output_name = set_list.mandatory_sets[0]
    set_output = cmds.ls(set_output_name)

    if set_output:
        return "Valid !\n\nSet output '{set}' exists.".format(
            set=str(set_output_name).strip("[]'")
        )
    else:
        return "Blocking !\n\nSet output '{set}' doesn't exists.".format(
            set=str(set_output_name).strip("[]'"))


def is_a_mesh(name):
    """
    Check if name corresponding to a mesh
    """
    return len(cmds.ls(name, type="mesh")) > 0


def sets_output_content_fnc(set_list):
    """
    Check that the existing set output have content.
    """
    set_output_name = set_list.mandatory_sets
    set_output = cmds.ls(set_output_name, sets=True)
    obj_in_set = None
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
                return "Valid !\n\n" \
                       "Set output contain at least one object of type 'mesh'."
            else:
                return "Warning !\n\n" \
                       "No object of type 'mesh' was found in the set output."
        else:
            return "Blocking !\n\n{} set output is empty.".format(sets_obj)
    else:
        return "Error : not set output find"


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
            return "Valid !\n\n" \
                   "Bake output contains 0 joint."
        else:
            there_are_joints = set_list.add_a_set("joint_in_bake_output", joint_set)
            if there_are_joints:
                return "Warning !\n\n" \
                       "Check the 'joint_in_bake_output' selection set.\n\n" \
                       "There {is_are} {joint} joint{s} in the bake output.".format(
                    is_are="are" if set_size > 1 else "is",
                    joint=set_size,
                    s="s" if set_size > 1 else ""
                )
            else:
                return "Error : creation set"
    else:
        return "Error : not bake output find"
