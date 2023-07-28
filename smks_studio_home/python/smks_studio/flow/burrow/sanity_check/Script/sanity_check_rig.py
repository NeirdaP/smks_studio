from functools import wraps

from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import get_set_output_content, \
    content_list, selected_objects
from smks_studio.flow.burrow.sanity_check.sanity_check_model import State, display_list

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
        if len(get_controllers()) == 0:
            return [State.ERROR, "No controller find."]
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
        len_set = len(result_dict["list of result"])
        if len_set == 0:
            return [State.VALID, result_dict["valid log"]]
        else:
            if set_list.add_a_set(result_dict["name of set"], result_dict["list of result"]):
                return [result_dict["type of error"], "Check the '{set}' selection set.\n\n" +
                        "There {is_are} {len} problematic element{s} :\n".format(
                            set=result_dict["name of set"],
                            is_are="are" if len_set > 1 else "is",
                            len=len_set,
                            s="s" if len_set > 1 else ""
                        ) + display_list(result_dict["list of result"])]
            else:
                return [State.ERROR, "Set was not created."]

    return check_controller


def get_controllers():
    """
    Return all controllers in the scene
    """
    result = []
    controllers = pm.ls('*_anim', type=('transform', 'joint'))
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

    for ctrl in get_controllers():
        connected_sets = pm.listConnections(ctrl, type='objectSet')
        connected_sets = [set_grp for set_grp in connected_sets if set_grp.getName() != name]
        if not connected_sets:
            setless_controllers.append(ctrl)
        else:
            for set_grp in connected_sets:
                if set_grp.getName() == set_list.mandatory_set[0]:
                    controller_in_set_output.append(ctrl)

    if len(setless_controllers) is not 0:
        # Some controller haven't set
        return {"list of result": setless_controllers, "valid log": valid_log, "name of set": name,
                "type of error": State.BLOCKING}
    else:
        if len(controller_in_set_output) is not 0:
            # Some controller is in set output
            return {"list of result": controller_in_set_output, "valid log": valid_log,
                    "name of set": name, "type of error": State.WARNING}
        else:
            return {"list of result": [], "valid log": valid_log, "name of set": name,
                    "type of error": State.VALID}


@decorator
def rotate_order_fnc(set_list):
    """
    Check for all controllers if it's not keyable or locked but visible in channel box.
    Controllers are curves with name contains "_anim".
    """
    valid_log = "All the controllers meets the requirements."
    name = "check_rotate_order"
    result = []

    for ctrl in get_controllers():
        # filter only transform (ctrl with a shape child)
        attr = ctrl + ".rotateOrder"
        key = pm.getAttr(attr, keyable=True)
        lock = pm.getAttr(attr, lock=True)
        channel_box = pm.getAttr(attr, channelBox=True)
        if key or lock or not channel_box:
            result.append(ctrl)

    return {"list of result": result, "valid log": valid_log, "name of set": name,
            "type of error": State.BLOCKING}


@decorator
def reference_mod_fnc(set_list):
    valid_log = "All input references have a parent."
    name = "check_reference_mod"
    if set_list.task_name == "Rig":
        return {"list of result": reference_mod_rig_fnc(set_list), "valid log": valid_log,
                "name of set": name, "type of error": State.WARNING}
    else:
        return {"list of result": reference_mod_shadding_fnc(set_list), "valid log": valid_log,
                "name of set": name, "type of error": State.BLOCKING}


def reference_mod_shadding_fnc(set_list):
    """
    Check that all input references has parent. get_set_output_content
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(maya_utils.filter_set_content(set_list.mandatory_set))
    references = []
    inputs = []
    for item in set_list.inputs:
        for name in maya_utils.reference_roots(item.namespace.get()):
            inputs.append(name)
    for value in filter_ref:
        value = "|" + value[:-2]
        for item in inputs:
            if item.startswith(value):
                references.append(item)

    return references


def reference_mod_rig_fnc(set_list):
    """
    Check for all input references if there have a parent.
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    result = []
    for item in set_list.inputs:
        namespace = item.namespace
        roots = maya_utils.reference_roots(namespace.get())
        for root in roots:
            parent = cmds.listRelatives(root, parent=True, fullPath=True)
            if parent == '|' or not parent:
                result.append(root)
    return result
