import enum

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None


class State(enum.Enum):
    INIT = ""
    VALID = "Valid"
    BLOCKING = "Blocking"
    WARNING = "Warning"
    ERROR = "Error"
    FIX = "Fix"


def make_log(result_dict):
    """
    Format the log message
    :param result_dict: list of elements retrieve by the function
    :return: the state, the message and the list
    :rtype: SanityCheckResult
    """
    from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
    result_list = result_dict["list of result"]

    len_set = len(result_list)
    if len_set == 0:
        return SanityCheckResult(State.VALID, result_dict["valid log"], result_list)

    else:
        message = "There {is_are} {len} problematic element{s} :".format(
            is_are="are" if len_set > 1 else "is",
            len=len_set,
            s="s" if len_set > 1 else ""
        )
        return SanityCheckResult(result_dict["type of error"], message, result_list)


def display_dict(dictionary):
    """
    Transform dict in str
    """
    result = ""
    for key in dictionary:
        paragraph = ">> " + str(key) + " :\n"
        paragraph = paragraph + display_list(dictionary[key])
        result = result + paragraph + "\n"
    return result


def display_list(list_of_items):
    """
    Transform list in str
    """
    list_of_items = [str(item) for item in list_of_items]
    return " - " + "\n - ".join(list_of_items)


def list_camera():
    """
    List all camera
    """
    result = []
    cameras = cmds.ls(type="camera")
    for cam in cameras:
        result.append(cam[:-5])
    return result


def list_root():
    """
    List all root group (group without parent) except camera
    """
    result = []
    cameras = list_camera()
    for items in cmds.ls(type='transform'):
        if cmds.listRelatives(items, parent=True) is None and items not in cameras:
            result.append(items)

    return result


def is_a_mesh(name):
    """
    Check if name corresponding to a mesh
    """
    return len(cmds.ls(name, type="mesh")) > 0


def list_all_no_end_with_suffix(name_list, suffix):
    """
    Check if each element of the list is a rendering mesh (is mesh and ends with "_msh")
    :return List: a list of all wrong element
    """
    result = []
    for name in name_list:
        if is_a_mesh(name) and name.endswith(suffix):
            result.append(name)
    return result


def diff(list1, list2):
    """
    Return list of all elements are neither in list1 nor in list2
    """
    return [i for i in list1 + list2 if i not in list1 or i not in list2]


def that_is_only_in_list1(list1, list2):
    """
    Return list of all elements are in list 1 but not in list2
    """
    return [i for i in list1 if i not in list2]


def intersection(list1, list2):
    """
    Return list of all elements are list1 and in list2
    """
    return [i for i in list1 if i in list2]
