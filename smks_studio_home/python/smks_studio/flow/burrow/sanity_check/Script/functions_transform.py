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
    result = SanityCheckResult(
        mutual_ressources.State.VALID,
        "All transforms are frozen",
        []
    )

    non_frozen_transforms = []
    obj_in_set = functions_output.content_list(functions_output.selected_objects(set_list), mode="transforms")

    for mesh in obj_in_set:
        translate = cmds.xform(mesh, t=True, q=True)
        rotate = cmds.xform(mesh, ro=True, q=True)
        scale = cmds.xform(mesh, s=True, q=True)
        if (
            translate != [0, 0, 0] or
            rotate != [0, 0, 0] or
            scale != [1, 1, 1]
        ):
            non_frozen_transforms.append(mesh)

    if non_frozen_transforms:
        result = SanityCheckResult(
            mutual_ressources.State.BLOCKING,
            "These objects are not frozen",
            non_frozen_transforms
        )

    return result


def freeze_transforms(result):
    cmds.makeIdentity(cmds.ls(type="transform"), a=True)


def check_vertex_transforms(set_list):
    obj_in_set = functions_output.content_list(functions_output.selected_objects(set_list))

    invalid_objects = []

    result = SanityCheckResult(
        mutual_ressources.State.VALID,
        "All vertices are frozen",
        []
    )

    for obj in obj_in_set:
        is_valid = True
        vertices = cmds.ls("{}.vtx[*]".format(obj))
        for axis in ("x", "y", "z"):
            if not is_valid:
                break
            values = cmds.getAttr("{}.pnt{}".format(vertices[0], axis))
            is_valid = all(value == 0.0 for value in values)
            if not is_valid:
                is_valid = False

        if not is_valid:
            invalid_objects.append(obj)

    if invalid_objects:
        result = SanityCheckResult(
            mutual_ressources.State.BLOCKING,
            "These objects have non frozen vertices",
            invalid_objects
        )

    return result