from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.functions_output import get_set_output_content
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult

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
    children = cmds.sets(set_list.mandatory_sets, q=True)
    children = children + cmds.listRelatives(set_list.mandatory_sets,
                                             allDescendents=True, fullPath=True)

    # Create a dict of all transforms key: full path value: name
    all_transforms = dict()
    for child in children:
        if cmds.objectType(child, isType='transform'):
            all_transforms[child] = child.split("|")[-1]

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
        result_log = "List of similar object name in the mandatory set :\n"
        return SanityCheckResult(State.BLOCKING, result_log, dict_result)


@decorator
def shapes_names_fnc(set_list):
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    import re
    obj_in_set = get_set_output_content(set_list).found_items
    result = []
    for obj in obj_in_set:
        parent_name = obj.split("|")[-2]
        shape_name = obj.split("|")[-1]

        # research = re.search('[0-9]+$', parent_name)
        #
        # if research:
        #     new_name = "{}Shape{}".format(parent_name[:research.start()],
        #                                   parent_name[research.start():])
        # else:
        #     new_name = "{}Shape".format(parent_name)
        new_name = "{}Shape".format(parent_name)

        if shape_name != new_name:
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
    import re

    for obj in result:
        parent_name = obj.split("|")[-2]
        # research = re.search('[0-9]+$', parent_name)
        #
        # if research:
        #     new_name = "{}Shape{}".format(parent_name[:research.start()],
        #                                   parent_name[research.start():])
        # else:
        #     new_name = "{}Shape".format(parent_name)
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
