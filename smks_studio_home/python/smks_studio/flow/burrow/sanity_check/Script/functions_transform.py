from smks_studio.flow.burrow.sanity_check.Script import (
    functions_output, mutual_ressources, functions_topology
)
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
try:
    import maya.cmds as cmds
except ImportError:
    cmds = None


def check_transform(set_list):
    """
    Check for any transforms on the given list
    """

    message = "All transforms are frozen."
    non_frozen_transforms = []
    obj_in_set = functions_output.content_list(functions_output.selected_objects(set_list), mode="transforms")

    for mesh in obj_in_set:
        translate = cmds.xform(mesh, t=True, q=True)
        rotate = cmds.xform(mesh, ro=True, q=True)
        scale = cmds.xform(mesh, s=True, q=True)

        if (
            not all(-0.0004 <= value <= 0.0004 for value in translate) or
            not all(-0.0004 <= value <= 0.0004 for value in rotate) or
            not all(0.9996 <= value <= 1.0004 for value in scale)
        ):
            non_frozen_transforms.append(mesh)

    return mutual_ressources.make_log({
        "list of result": non_frozen_transforms,
        "valid log": message,
        "type of error": mutual_ressources.State.WARNING
    })


def freeze_transforms(result):
    cmds.makeIdentity(cmds.ls(type="transform"), a=True)


def flatten_list(list_to_flatten):
    # defining an empty list
    flatlist = []
    # Iterating through the outer list
    for item in list_to_flatten:
        if type(item) is list or type(item) is tuple:
            # If the item is of the list type, iterating through the sub-list
            for element in item:
                flatlist.append(element)
        else:
            flatlist.append(item)
    return flatlist
