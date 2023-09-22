from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.functions_output import get_set_output_content
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.common.dcc_scripts.maya.utils import list_set_content

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

"""
All the functions present in the 'Nomenclature' category.
"""


def decorator(function):
    @wraps(function)  # essential to conserve the doc
    def check_input(set_list, option=""):
        output_content = get_set_output_content(set_list, option)
        if output_content.state == State.ERROR:
            return output_content
        else:
            return function(set_list)

    return check_input


@decorator
def homonyms_fnc(set_list):
    """
    Check for similar object name in the scene.
    """
    # Create list of all children
    children = list_set_content(set_list.mandatory_sets, True)

    # Create a dict of all transforms key: full path value: name
    all_transforms = dict()
    for child in children:
        if cmds.objectType(child, isType='transform'):
            if set_list.is_compound_asset:
                all_transforms[child] = child.split("|")[-1]
            else:
                all_transforms[child] = child.split("|")[-1].split(":")[-1]

    all_unique_name = list(set(all_transforms.values()))

    dict_result = dict()
    for item in all_unique_name:
        # List all path(=key) with the same name(=value)
        result = [path for (path, name) in all_transforms.items() if name == item]

        if len(result) > 1:
            dict_result[item] = result

    if len(dict_result) == 0:
        return SanityCheckResult(State.VALID, "There is no homonym in the set output.", [])
    else:
        result = []
        for items in dict_result.values():
            for item in items:
                result.append(item)
        result_log = "List of similar object name in the mandatory set :\n"
        return SanityCheckResult(State.BLOCKING, result_log, result)


@decorator
def shapes_names_fnc(set_list):
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    obj_in_set = get_set_output_content(set_list).found_items
    result = []
    from smks_studio.flow.burrow.sanity_check.Script.functions_topology \
        import intermediate_shape_fnc
    intermediate_shape_result = intermediate_shape_fnc(set_list)
    if intermediate_shape_result.state is not State.VALID:
        message = "Please Valid Intermediate Shape before re try this check."
        return SanityCheckResult(State.ERROR, message, [])
    else:
        for obj in obj_in_set:
            parent_name = obj.split("|")[-2]
            shape_name = obj.split("|")[-1]

            if set_list.task_name == "Rig" and ":" in parent_name:
                break
            if shape_name != "{}Shape".format(parent_name):
                result.append(obj)

        if not result:
            message = "All shape's names correspond to their parent transform in the set output."
            return SanityCheckResult(State.VALID, message, [])
        else:
            return SanityCheckResult(State.BLOCKING,
                                     "List of objects whose shape names doesn't match :\n", result)


def fix_shapes_names(result):
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    for obj in result.found_items:
        parent_name = obj.split("|")[-2]
        new_name = "{}Shape".format(parent_name)
        cmds.rename(obj, new_name)


def root_group_fnc(set_list):
    """
    Check existence of a unique root group.
    Group must be not empty and correctly named.
    """
    root_group_name = set_list.root_group
    selection = cmds.ls(root_group_name)
    roots = list_root()
    if selection is not None and not selection:
        return SanityCheckResult(State.BLOCKING, "{} doesn't exist.".format(root_group_name), [])
    else:
        node = cmds.listRelatives(selection[0], children=True)
        if not node:
            if set_list.task_name == "Rig":
                return SanityCheckResult(State.WARNING, "{} is empty.".format(root_group_name), [])
            else:
                return SanityCheckResult(State.BLOCKING, "{} is empty.".format(root_group_name), [])
        else:
            if root_group_name in roots:
                if set_list.task_name == "Rig":
                    if len(roots) != 1:
                        return SanityCheckResult(State.WARNING,
                                                 "{} isn't the only root group.".format(
                                                     root_group_name), [])
                    else:
                        return SanityCheckResult(State.VALID, "{} is the only root group.".format(
                            root_group_name), [])
                else:
                    return SanityCheckResult(State.VALID, "{} is the root group.".format(
                        root_group_name), [])
            else:
                return SanityCheckResult(State.BLOCKING, "{} isn't a root group.".format(
                    root_group_name), [])


def check_posing_output_fnc(set_list):
    """
    Check all elements of posing output aren't in set output, if posing output exist
    """
    if len(set_list.posing_sets) > 0:
        posing_output = set_list.posing_sets[0]
        selection = cmds.ls(posing_output)
        if len(selection) > 0:
            node = cmds.listRelatives(selection, children=True)
            node_output = cmds.listRelatives(set_list.mandatory_sets, children=True)
            result = []
            for item in node:
                if item in node_output:
                    result.append(item)
            if len(result) > 0:
                blocking_message = "Some elements of the posing output: {} are " \
                                   "in the set output: {}".format(posing_output,
                                                                  set_list.mandatory_sets)
                return SanityCheckResult(State.BLOCKING, blocking_message, result)
            else:
                valid_message = "The posing output is Ok"
                return SanityCheckResult(State.VALID, valid_message, [])
        else:
            valid_message = "The posing output is empty"
            return SanityCheckResult(State.VALID, valid_message, [])
    else:
        return SanityCheckResult(State.ERROR, "There is not posing output", [])




