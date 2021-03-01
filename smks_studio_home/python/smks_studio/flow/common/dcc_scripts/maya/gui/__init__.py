# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """


def find_main_window():
    try:
        import maya.OpenMayaUI as omui
    except ImportError:
        from qtpy import QtWidgets
        tll = QtWidgets.QApplication.instance().topLevelWidgets()
        mwl = [tl for tl in tll if tl.__class__.__name__ == 'QMainWindow']
        if not mwl:
            # try standalone main window
            mwl = [tl for tl in tll if isinstance(tl, QtWidgets.QMainWindow)]
            if not mwl:
                raise Exception('Could not find the Main Window. PlayBlast Panel creation aborted.')
        return mwl[0]

    try:
        from shiboken import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance

    from qtpy import QtWidgets

    main_window_ptr = omui.MQtUtil.mainWindow()
    main_window = wrapInstance(long(main_window_ptr), QtWidgets.QMainWindow)
    return main_window
