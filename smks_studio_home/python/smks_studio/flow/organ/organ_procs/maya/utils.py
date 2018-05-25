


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
