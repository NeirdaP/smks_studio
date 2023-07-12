"""
Camera utils
"""
import logging


try:
    import maya.cmds as cmds
    import maya.mel as mel
    import maya.OpenMaya as OpenMaya
except (ImportError, SyntaxError) as e:
    logging.getLogger("kabaret.smks_studio.maya").exception(
        "Cannot import cmds ! You should use this module in Maya"
    )
    cmds = None
    mel = None
    OpenMaya = None


def get_camera(name, type="camera"):
    return cmds.ls(name, type=type)[0]


def get_cameras(name, type="camera"):
    return cmds.ls(name, type=type)


def get_user_cameras():
    cameras = cmds.ls("::*", type="camera")
    return [camera for camera in cameras
            if cmds.listRelatives(camera, p=True)[0] not in ('front', 'persp', 'side', 'top')]


def remove_cameras():
    """
    Remove all cameras in the scene apart from base cams
    """
    base_cams = ["persp", "top", "front", "side"]
    for cam in cmds.ls(type="camera"):
        transform = cmds.listRelatives(cam, p=True)
        if transform not in base_cams:
            cmds.delete(transform)


def fit_camera_to_objects(
    camera, objects, value_setter, filling_score=0.85, min_value=0.001, max_value=100, max_iteration=100,
    error_margin=0.01
):
    """
    This function help to fit objects into camera view, it uses binary search to check the better configuration
    to do that it need a function to set the right attribute using a float parameter which evolve according to
    how the camera change after the call of this function

    based on
    https://video.stackexchange.com/questions/23382/maya-python-worldspace-to-screenspace-coordinates

    :param camera: camera to modify
    :param objects: objects to fit on
    :param (float)->None value_setter:
    :param min_value: the minimum parameter value the value_setter can get
    :param max_value: the maximum parameter value the value_setter can get
    :param max_iteration: the maximum call count of value_setter
    :param filling_score: the score of filling the function has to reach, between 0 and 1 (0%-100%)
    :param error_margin: error margin of the filling score
    :return: the center of the given object, can be used to move vertically the camera
    """
    # get the dagPath to the camera shape node
    selList = OpenMaya.MSelectionList()
    selList.add(camera)
    camera = OpenMaya.MDagPath()
    selList.getDagPath(0, camera)
    camera.extendToShape()

    start = min_value
    end = max_value
    iter = 0
    increment = min(min_value if min_value != 0 else 1, (max_value-min_value) / (max_iteration*max_iteration))
    rounder = 1 / increment
    bounding_box = cmds.exactWorldBoundingBox(objects)

    p1 = bounding_box[:3]
    p2 = bounding_box[3:]
    length = 0

    y1 = 0
    y2 = 1

    while (abs(end - start) > increment or abs(filling_score-length) > 0.5) and iter < max_iteration:
        mid = int(rounder * (end + start) / 2) / rounder
        value_setter(mid)

        camInvMtx = camera.inclusiveMatrix().inverse()

        fnCam = OpenMaya.MFnCamera(camera)
        mFloatMtx = fnCam.projectionMatrix()
        projMtx = OpenMaya.MMatrix(mFloatMtx.matrix)

        mPoint = OpenMaya.MPoint(p1[0], p1[1], p1[2]) * camInvMtx * projMtx
        x1 = (mPoint[0] / mPoint[3] / 2 + .5)
        y1 = (mPoint[1] / mPoint[3] / 2 + .5)

        mPoint = OpenMaya.MPoint(p2[0], p2[1], p2[2]) * camInvMtx * projMtx
        x2 = (mPoint[0] / mPoint[3] / 2 + .5)
        y2 = (mPoint[1] / mPoint[3] / 2 + .5)
        # print(p1, p2)
        length = max(abs(x2 - x1), abs(y2 - y1))
        print(iter, length, filling_score, start, end)
        if length > filling_score+error_margin:
            start = mid + increment
        elif length < filling_score-error_margin:
            end = mid
        else:
            break
        iter = iter + 1

    # (1 - (y2 - y1) / 2) -> if the middle of vertical filling is greater than 0.5
    # then the camera should be risen
    y = (p2[1] - p1[1]) * (1 - (y2 - y1) / 2)
    print(bounding_box, y, length)
    return y


def get_visible_viewport():
    model_panels = cmds.getPanel(type='modelPanel') or []
    if cmds.getPanel(wf=True) in model_panels:
        return cmds.getPanel(wf=True)

    visible_panel = cmds.getPanel(visiblePanels=True) or []
    for panel in model_panels:
        if panel in visible_panel:
            cmds.setFocus(panel)
            return panel
    return None


def set_current_camera(camera, model_camera=None):
    model_panel = model_camera or get_visible_viewport()
    cmds.lookThru(model_panel, camera)
