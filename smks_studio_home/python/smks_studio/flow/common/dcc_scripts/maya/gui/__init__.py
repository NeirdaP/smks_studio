# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """


def find_main_window():
    try:
        from shiboken import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance

    import maya.OpenMayaUI as omui
    from qtpy import QtWidgets

    main_window_ptr = omui.MQtUtil.mainWindow()
    main_window = wrapInstance(long(main_window_ptr), QtWidgets.QMainWindow)
    return main_window
