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
def controllers_in_set_fnc(set_list):
    """
    Check if all controllers are contained in a selection set except the set output.
    """
    valid_log = "All the controllers are present in at least one selection set" \
                " whose not set output."
    setless_controllers = []
    controller_in_set_output = []
    name = "check_controllers"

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
        # Some controller haven't set
        return {"list of result": setless_controllers, "valid log": valid_log,
                "type of error": State.BLOCKING}
    else:
        if len(controller_in_set_output) is not 0:
            # Some controller is in set output
            return {"list of result": controller_in_set_output, "valid log": valid_log,
                    "type of error": State.WARNING}
        else:
            return {"list of result": [], "valid log": valid_log, "type of error": State.VALID}


def fix_controllers_in_set(result):
    if result.state == State.BLOCKING:
        cmds.sets(result.found_items, n="all_anim_set")
    else:
        cmds.delete(result.found_items)


@decorator
def rotate_order_fnc(set_list):
    """
    Check for all controllers if it's not keyable or locked but visible in channel box.
    Controllers are curves with name contains "_anim".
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
    """
    Fix rotateOrder of all controller in problematic_items
    """
    for item in result.found_items:
        attr = item + ".rotateOrder"
        pm.setAttr(attr, keyable=False)
        pm.setAttr(attr, lock=False)
        pm.setAttr(attr, channelBox=True)


def reference_mod_fnc(set_list):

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


def sets_gpu_controller_fnc(set_list):
    """
    Check for existing sets output.
    """
    set_gpu_controller = set_list.gpu_controller
    set_output = cmds.ls(set_gpu_controller)

    if set_output:
        message = "Set GPU controllers : '{set}' exists.".format(set=set_gpu_controller)
        return SanityCheckResult(State.VALID, message, [])
    else:
        message = "Set GPU controllers : '{set}' doesn't exists.".format(set=set_gpu_controller)
        return SanityCheckResult(State.BLOCKING, message, [])


def sets_gpu_controller_content_fnc(set_list):
    """
    Check that the existing set output have content.
    """
    set_gpu_controller = set_list.gpu_controller
    set_output = cmds.ls(set_gpu_controller)

    if set_output:
        obj_in_set = cmds.listRelatives(set_output[0], allDescendents=True, path=True)
        if not obj_in_set:
            return SanityCheckResult(State.BLOCKING, "{} is empty.".format(set_gpu_controller), [])
        else:
            return SanityCheckResult(State.VALID, "{} is ok.".format(set_gpu_controller), [])
    else:
        return SanityCheckResult(State.ERROR, "None Set GPU controllers find.", [])


def change_coordinates_ref_fnc(set_list):
    """
    Check references was not modified (translate, rotate and scale).
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(maya_utils.filter_set_content(set_list.mandatory_sets))
    intermediate_result = []
    result = []
    for ref in pm.listReferences():
        if str(ref.refNode) in filter_ref:
            for edit in ref.getReferenceEdits(editCommand='setAttr'):
                if "translate" in edit or "rotate" in edit or "scale" in edit:
                    # splitting the line to retrieve the path
                    long_path = edit.split()[1].split(".")[0]
                    intermediate_result.append(long_path)

    # remove duplicates
    [result.append(path) for path in intermediate_result if path not in result]
    if len(result) > 0:
        return SanityCheckResult(State.WARNING, "Some references have been modified.", result)
    else:
        return SanityCheckResult(State.VALID, "All references are ok.", [])


def change_uv_ref_fnc(set_list):
    """
    Check uv references was not modified.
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
        return SanityCheckResult(State.WARNING, "Some uv references have been modified :", result)
    else:
        return SanityCheckResult(State.VALID, "All uv references are ok.", [])
