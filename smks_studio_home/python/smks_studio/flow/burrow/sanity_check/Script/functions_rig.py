from functools import wraps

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


def decorator(function):
    @wraps(function)  # essential to conserve the doc
    def check_controller(set_list):
        if len(get_controllers(set_list.controller_names)) == 0:
            return SanityCheckResult(State.ERROR, "No controller find.", [])
        else:
            return make_log(function(set_list))

    return check_controller


def get_controllers(names):
    """
    Return all controllers in the scene
    """
    result = []
    controllers = []
    for name in names:
        controllers = controllers + pm.ls(name, type=('transform', 'joint'))
    for ctrl in controllers:
        if ctrl.getShapes(type='nurbsCurve'):
            result.append(ctrl)
    return result


@decorator
def controllers_containment_fnc(set_list):
    """Check if all controllers are contained in a selection set that is not the task's set output.
    """
    valid_log = "All the controllers are contained in at least one selection set whose not the " \
        "task's set output."
    setless_controllers = []
    controller_in_set_output = []
    name = "check_controllers_containment"

    for ctrl in get_controllers(set_list.controller_names):
        connected_sets = pm.listConnections(ctrl, type='objectSet')
        connected_sets = [set_grp for set_grp in connected_sets if set_grp.getName() != name]
        if not connected_sets:
            setless_controllers.append(ctrl)
        else:
            for set_grp in connected_sets:
                if set_grp.getName() in set_list.mandatory_sets:
                    controller_in_set_output.append(ctrl)

    if len(setless_controllers) is not 0:
        # Some controllers are not contained in a set
        return {"list of result": setless_controllers, "valid log": valid_log,
                "type of error": State.BLOCKING}
    else:
        if len(controller_in_set_output) is not 0:
            # Some controllers are in the task's set output
            return {"list of result": controller_in_set_output, "valid log": valid_log,
                    "type of error": State.WARNING}
        else:
            return {"list of result": [], "valid log": valid_log, "type of error": State.VALID}


def fix_controllers_containment(result):
    if result.state == State.BLOCKING:
        name = "all_anim_set"
        if len(cmds.ls(name)) > 0:
            pm.sets(name, include=result.found_items)
        else:
            cmds.sets(result.found_items, n=name)
    else:
        cmds.delete(result.found_items)


@decorator
def rotate_order_fnc(set_list):
    """Check that all controllers are not keyable or locked but visible in the channel box.
    Controllers are curves that containing the suffix '_anim'.
    """
    valid_log = "All the controllers meets the requirements."
    result = []

    for ctrl in get_controllers(set_list.controller_names):
        # filter only transform (ctrl with a shape child)
        attr = ctrl + ".rotateOrder"
        key = pm.getAttr(attr, keyable=True)
        lock = pm.getAttr(attr, lock=True)
        channel_box = pm.getAttr(attr, channelBox=True)
        if key or lock or not channel_box:
            result.append(ctrl)

    return {"list of result": result, "valid log": valid_log, "type of error": State.BLOCKING}


def fix_rotate_order(result):
    """Fix for 'rotate_order_fnc'.
    """
    for item in result.found_items:
        attr = item + ".rotateOrder"
        pm.setAttr(attr, keyable=False)
        pm.setAttr(attr, lock=False)
        pm.setAttr(attr, channelBox=True)


def references_mod_fnc(set_list):
    """Check for any input references that do not have parent.
    """
    if set_list.task_name == "Rig":
        return reference_mod_rig_fnc(set_list)
    else:
        return reference_mod_shadding_fnc(set_list)


def reference_mod_shadding_fnc(set_list):
    """
    Check that all input references has parent. get_set_output_content
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(maya_utils.filter_set_content(set_list.mandatory_sets))
    references = []
    inputs = []
    valid_log = "All input references have a parent."
    for item in set_list.inputs:
        for name in maya_utils.reference_roots(item.namespace.get()):
            inputs.append(name)
    for value in filter_ref:
        value = "|" + value[:-2]
        for item in inputs:
            if item.startswith(value):
                references.append(item)

    return make_log({"list of result": references, "valid log": valid_log,
                     "type of error": State.BLOCKING})


def reference_mod_rig_fnc(set_list):
    """
    Check for all input references if there have a parent.
    """
    if len(get_controllers(set_list.controller_names)) == 0:
        return SanityCheckResult(State.ERROR, "No controller find.", [])

    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    result = []
    valid_log = "All input references have a parent."

    for item in set_list.inputs:
        namespace = item.namespace
        roots = maya_utils.reference_roots(namespace.get())
        for root in roots:
            parent = cmds.listRelatives(root, parent=True, fullPath=True)
            if parent == '|' or not parent:
                result.append(root)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})


def gpu_controller_fnc(set_list):
    """Check that the GPU Controller set exists.
    """
    set_gpu_controller = set_list.gpu_controller
    set_output = cmds.ls(set_gpu_controller)

    if set_output:
        message = "GPU Controller set '{set}' exists.".format(set=set_gpu_controller)
        return SanityCheckResult(State.VALID, message, [])
    else:
        message = "GPU Controller set '{set}' does not exist.".format(set=set_gpu_controller)
        return SanityCheckResult(State.BLOCKING, message, [])


def gpu_controller_content_fnc(set_list):
    """Check that the GPU Controller contains at least one element.
    """
    set_gpu_controller = set_list.gpu_controller
    set_output = cmds.ls(set_gpu_controller)

    if set_output:
        obj_in_set = cmds.listRelatives(set_output[0], allDescendents=True, path=True)
        if not obj_in_set:
            message = "GPU Controller '{}' is empty.".format(set_gpu_controller)
            return SanityCheckResult(State.BLOCKING, message, [])
        else:
            message = "GPU Controller '{}' contains at least one element.".format(
                set_gpu_controller
            )
            return SanityCheckResult(State.VALID, message, [])
    else:
        message = "No GPU Controller set found."
        return SanityCheckResult(State.ERROR, message, [])


def reference_edits_coordinates_fnc(set_list):
    """
    Check for any coordinates edits on references (translate, rotate and scale).
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(maya_utils.filter_set_content(set_list.mandatory_sets))
    intermediate_result = []
    result = []
    for ref in pm.listReferences():
        if str(ref.refNode) in filter_ref:
            for edit in ref.getReferenceEdits(editCommand='setAttr', failedEdits=False):
                if "translate" in edit or "rotate" in edit or "scale" in edit:
                    # splitting the line to retrieve the path
                    long_path = edit.split()[1].split(".")[0]
                    intermediate_result.append(long_path)

    # remove duplicates
    [result.append(path) for path in intermediate_result if path not in result]
    if len(result) > 0:
        message = "The following reference{} have coordinates edits :".format("s" if len(result) > 1 else "")
        return SanityCheckResult(State.WARNING, message, result)
    else:
        message = "No coordinates edits have been detected on references."
        return SanityCheckResult(State.VALID, message, [])


def reference_edits_uvs_fnc(set_list):
    """Check for any UVs edits on references.
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(maya_utils.filter_set_content(set_list.mandatory_sets))
    intermediate_result = []
    result = []
    for ref in pm.listReferences():
        if str(ref.refNode) in filter_ref:
            for edit in ref.getReferenceEdits(editCommand='setAttr'):
                if "uvPivot" in edit:
                    # splitting the line to retrieve the path
                    long_path = edit.split()[1].split(".")[0]
                    intermediate_result.append(long_path)

    # remove duplicates
    [result.append(path) for path in intermediate_result if path not in result]

    if len(result) > 0:
        letter = "s" if len(result) > 1 else ""
        message = "The following reference{} have UVs edits :".format(letter)
        return SanityCheckResult(State.WARNING, message, result)
    else:
        message = "No UVs edits have been found on references."
        return SanityCheckResult(State.VALID, message, [])
