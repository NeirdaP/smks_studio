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
    VALID = "Valid !"
    BLOCKING = "Blocking !"
    WARNING = "Warning !"
    ERROR = "Error !"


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
