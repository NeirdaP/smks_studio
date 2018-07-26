def get_main_window(on_fail_message):

    from qtpy import QtWidgets

    import shiboken #@UnresolvedImport
    import maya.OpenMayaUI #@UnresolvedImport
    
    mw = None
    ptr = maya.OpenMayaUI.MQtUtil.mainWindow()
    if ptr is not None:
        mw = shiboken.wrapInstance(long(ptr), QtWidgets.QMainWindow)
    if not mw:
        raise RuntimeError('Could not find the Main Window. '+on_fail_message)
    return mw

def visible_assets_in_cameras(cameras_name, frame):
    """

    :param cameras_name: list of camera name to check
    :param shots_info: list of dict describing shots ranges ("first", "end")
    :return:
    """
    import maya.OpenMaya as om
    import maya.OpenMayaUI as mui
    import maya.cmds

    activeView = mui.M3dView.active3dView()

    maya_cameras = maya.cmds.ls(long=True, cameras=True)
    cameras = []
    for render_cam in cameras_name:
        cameras = cameras + [cam_name for cam_name in maya_cameras if render_cam in cam_name]

    window = maya.cmds.window(title="Kabaret Casting Finder", widthHeight=(500, 500))
    maya.cmds.paneLayout()
    pan = maya.cmds.modelPanel()
    maya.cmds.showWindow(window)

    assets = maya.cmds.listRelatives('_ASSETS_|Bank', fullPath=True, allDescendents=True)

    visible_assets = set()
    maya.cmds.currentTime(frame)
    for camera in cameras:
        maya.cmds.modelPanel(pan, e=True, camera=camera)
        om.MGlobal.selectFromScreen(0, 0, activeView.portWidth(), activeView.portHeight(), om.MGlobal.kReplaceList)
        items = maya.cmds.ls(assets, sl=True, objectsOnly=True)
        for item in items:
            visible_assets.add(item.split(':')[0])
    maya.cmds.deleteUI(window, window=True)
    return visible_assets