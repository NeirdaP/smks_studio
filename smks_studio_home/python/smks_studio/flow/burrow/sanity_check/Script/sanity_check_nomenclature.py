from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import get_set_output_content
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None
"""
All functions use by sanity check in Nomenclature category
"""


def decorator(function):
    @wraps(function)  # essential to conserve the doc
    def check_input(set_list, set_name, option=""):
        output_content = get_set_output_content(set_list, option)
        if output_content[0] == State.ERROR:
            return output_content
        else:
            return function(set_list, set_name)

    return check_input


@decorator
def homonyms_fnc(set_list, set_name):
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
        return [State.VALID, "There is no homonym in the set output."]
    else:
        if set_list.add_a_set(set_name, dict_result):
            result_log = "Check the '{set_output}' selection set.\n\n" \
                         "List of similar object name in the mandatory set :\n" \
                         "{mandatory_list}\n\n".format(
                            set_output=set_name,
                            mandatory_list=display_dict(dict_result)
                         )
            return [State.BLOCKING, result_log]
        else:
            return [State.ERROR, "Set was not created."]


@decorator
def shapes_names_fnc(set_list, name_set):
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    obj_in_set = get_set_output_content(set_list)[1]
    store_transforms = []
    different = []

    short_name_transforms = [node.split("|")[-2] for node in obj_in_set]
    short_name_shapes = [node.split("|")[-1] for node in obj_in_set]

    for transform in short_name_transforms:
        transform_to_shape = "{}Shape".format(transform)
        if transform not in store_transforms:
            if short_name_shapes[short_name_transforms.index(transform)] != transform_to_shape:
                if cmds.listConnections(obj_in_set[short_name_transforms.index(transform)],
                                        connections=True) \
                        and cmds.ls(obj_in_set[short_name_transforms.index(transform)],
                                    noIntermediate=True):
                    different.append(obj_in_set[short_name_transforms.index(transform)])

            store_transforms.append(transform)

    if not different:
        return [State.VALID,
                "All shape's names correspond to their parent transform in the set output."]
    else:
        shapes_names_set = set_list.add_a_set(name_set, different)
        if shapes_names_set:
            return [State.BLOCKING,
                    "Check the '{set}' selection set.\n\n"
                    "List of objects whose shape names doesn't match :\n"
                    "{list}".format(
                        set=name_set,
                        list=display_list(different)
                    )]
        else:
            return [State.ERROR, "Set was not created."]


def root_group_fnc(set_list):
    """
    Check existence of a unique root group.
    Group must be not empty and correctly named.
    """
    root_group_name = set_list.root_group
    selection = cmds.ls(root_group_name)
    roots = list_root()
    if selection is not None and not selection:
        return [State.BLOCKING, "{} doesn't exist.".format(root_group_name)]
    else:
        node = cmds.listRelatives(selection[0], children=True)
        if not node:
            if set_list.task_name == "Rig":
                return [State.WARNING, "{} is empty.".format(root_group_name)]
            else:
                return [State.BLOCKING, "{} is empty.".format(root_group_name)]
        else:
            if root_group_name in roots:
                if set_list.task_name == "Rig":
                    if len(roots) != 1:
                        return [State.WARNING,
                                "{} isn't the only root group.".format(root_group_name)]
                    else:
                        return [State.VALID, "{} is the only root group.".format(root_group_name)]
                else:
                    return [State.VALID, "{} is the root group.".format(root_group_name)]
            else:
                return [State.BLOCKING, "{} isn't a root group.".format(root_group_name)]
