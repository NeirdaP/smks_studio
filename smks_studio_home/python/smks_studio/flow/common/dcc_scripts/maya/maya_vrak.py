import os
import logging

from qtpy import QtWidgets


def current_window():
    import slop.gui.embedded
    return slop.gui.embedded.MAIN_WIN


def reboot():
    import vrak
    import smks_studio.vrak
    from smks_studio.utils.python import rreload
    import slop.gui.embedded

    main_window = slop.gui.embedded.MAIN_WIN
    if main_window:
        if main_window.isVisible():
            i = 0
            max_try = 2
            while i < max_try and not main_window.close():
                i = i + 1
        main_window.deleteLater()
        slop.gui.embedded.MAIN_WIN = None
    print("Reboot VRAK...")
    rreload(vrak)
    rreload(smks_studio.vrak)


def show(proj_name, project_python_path, stage_path=None):
    import slop.gui.embedded

    from maya.OpenMayaUI import MQtUtil
    try:
        from shiboken import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance

    mayaMainWindowPtr = MQtUtil.mainWindow()
    try:
        main_window = wrapInstance(long(mayaMainWindowPtr), QtWidgets.QMainWindow)
    except NameError:
        main_window = wrapInstance(int(mayaMainWindowPtr), QtWidgets.QMainWindow)

    import vrak
    vrak_path = os.path.dirname(vrak.__file__)

    import smks_studio.vrak
    smks_vrak_path = os.path.dirname(smks_studio.vrak.__file__)

    os.environ['SLOP_PLUGIN_PATH'] = ';'.join((vrak_path, smks_vrak_path))
    os.environ['SMKS_PROJ'] = proj_name
    os.environ['SMKS_PROJ_PYTHON_PATH'] = project_python_path

    argv = []

    if stage_path is not None:
        argv += [stage_path]

    slop.gui.embedded.show('VRAK', main_window, argv)

    # Patch the main window for maya fucking focus behavior:
    # see http://alamoureux.net/2015/02/09/qtmaya-switch-focus-sur-les-widgets-qt/
    def EatKeyPress(*args):
        logging.debug("Catch %r" % args)

    slop.gui.embedded.MAIN_WIN.keyPressEvent = EatKeyPress
