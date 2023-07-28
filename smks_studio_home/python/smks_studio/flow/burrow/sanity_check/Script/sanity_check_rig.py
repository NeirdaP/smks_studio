from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import get_set_output_content, \
    content_list, selected_objects
from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State, display_list

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None
def no_present_log(name):
    return "There is no {name} present in the set output.".format(name=name)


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
        result_list = result_dict["list of result"]
        option = "."
        if result_dict["show list"]:
            option = ":\n" + display_list(result_list)

        len_set = len(result_list)
        if len_set == 0:
            return [State.VALID, result_dict["valid log"]]
        else:
            if set_list.add_a_set(result_dict["name of set"], result_list):
                return [result_dict["type of error"], "Check the '{set}' selection set.\n\n" +
                        "There {is_are} {len} problematic element{s} in the set output".format(
                            set=result_dict["name of set"],
                            is_are="are" if len_set > 1 else "is",
                            len=len_set,
                            s="s" if len_set > 1 else ""
                        ) + option]
            else:
                return [State.ERROR, "Set was not created."]

    return check_input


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


def controllers_in_set_fnc(set_list):
    """
    Check if all controllers are contained in a selection set except the set output.
    """
    result_logger = "Valid !\n\nAll the controllers are present in at least one selection set whose not set output."
    setless_controllers = []
    controller_in_set_output = []
    name = "check_controllers"
    controllers = get_controllers()
    if len(controllers) == 0:
        return "Error !\n\nNo controller find."

    for ctrl in controllers:
        connected_sets = pm.listConnections(ctrl, type='objectSet')
        connected_sets = [set_grp for set_grp in connected_sets if set_grp.getName() != name]
        if not connected_sets:
            setless_controllers.append(ctrl)
        else:
            for set_grp in connected_sets:
                if set_grp.getName() == set_list.mandatory_set[0]:
                    controller_in_set_output.append(ctrl)

    nb_setless_controllers = len(setless_controllers)
    nb_controller_in_set_output = len(controller_in_set_output)
    if nb_setless_controllers is not 0:
        # Some controller haven't set
        controllers_set = set_list.add_a_set(name, setless_controllers)
        if controllers_set:
            result_logger = "Blocking !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {controller} controller{s} without set :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_setless_controllers > 1 else "is",
                controller=nb_setless_controllers,
                s="s" if nb_setless_controllers > 1 else "",
                list=display_list(setless_controllers)
            )
        else:
            result_logger = "Error : creation set"
    else:
        if nb_controller_in_set_output is not 0:
            # Some controller is in set output
            controllers_set = set_list.add_a_set(name, controller_in_set_output)
            if controllers_set:
                result_logger = "Warning !\n\n" \
                                "Check the '{set}' selection set.\n\n" \
                                "There {is_are} {controller} controller{s} in set output :\n" \
                                "{list}".format(
                    set=name,
                    is_are="are" if nb_controller_in_set_output > 1 else "is",
                    controller=nb_controller_in_set_output,
                    s="s" if nb_controller_in_set_output > 1 else "",
                    list=display_list(controller_in_set_output)
                )
            else:
                result_logger = "Error : creation set"
    return result_logger


def rotate_order_fnc(set_list):
    """
    Check for all controllers if it's not keyable or locked but visible in channel box.
    Controllers are curves with name contains "_anim".
    """
    result_logger = "Valid !\n\nAll the controllers meets the requirements."
    result = []
    controllers = get_controllers()

    if len(controllers) == 0:
        return "Error !\n\nNo controller find."
    for ctrl in controllers:
        # filter only transform (ctrl with a shape child)
        attr = ctrl + ".rotateOrder"
        key = pm.getAttr(attr, keyable=True)
        lock = pm.getAttr(attr, lock=True)
        channel_box = pm.getAttr(attr, channelBox=True)
        if key or lock or not channel_box:
            result.append(ctrl)

    nb_controller = len(result)
    if nb_controller > 0:
        name = "check_rotate_order"
        rotate_order_set = set_list.add_a_set(name, result)
        if rotate_order_set:
            result_logger = "Blocking !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {controller} controller{s} " \
                            "which are non visible in channel box or locked or not keyable :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_controller > 1 else "is",
                controller=nb_controller,
                s="s" if nb_controller > 1 else "",
                list=display_list(result)
            )
        else:
            result_logger = "Error : creation set"
    return result_logger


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
    result_logger = "Valid !\n\nAll input references have a parent."
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(
        maya_utils.filter_set_content(set_list.mandatory_set[0]))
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

    nb_result = len(references)
    if nb_result > 0:
        name = "check_reference_mod"
        reference_mod_set = set_list.add_a_set(name, references)
        if reference_mod_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} reference{s} with no parent :".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else ""
            )
            result_logger = result_logger + "\n" + display_list(references)
        else:
            result_logger = "Error : creation set"
    return result_logger


def reference_mod_rig_fnc(set_list):
    """
    Check for all input references if there have a parent.
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    result_logger = "Valid !\n\nAll input references have a parent."
    result = []
    for item in set_list.inputs:
        namespace = item.namespace
        roots = maya_utils.reference_roots(namespace.get())
        for root in roots:
            parent = cmds.listRelatives(root, parent=True, fullPath=True)
            if parent == '|' or not parent:
                result.append(root)

    nb_result = len(result)
    if nb_result > 0:
        name = "check_reference_mod"
        reference_mod_set = set_list.add_a_set(name, result)
        if reference_mod_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} reference{s} with no parent :".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else ""
            )
            result_logger = result_logger + "\n" + display_list(result)
        else:
            result_logger = "Error : creation set"
    return result_logger
