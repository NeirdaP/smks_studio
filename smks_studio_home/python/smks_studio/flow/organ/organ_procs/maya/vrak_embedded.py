import os
import logging

from qtpy import QtWidgets


def current_window():
    import slop.gui.embedded
    return slop.gui.embedded.MAIN_WIN


def reboot():
    import slop
    import vrak
    import smks_studio.vrak
    import slop.gui.embedded

    main_window = slop.gui.embedded.MAIN_WIN
    if main_window and main_window.isVisible():
        i = 0
        max_try = 2
        while i < max_try and not main_window.close():
            i = i + 1
        slop.gui.embedded.MAIN_WIN = None
    print("Reboot VRAK...")
    
    import sys
    from six.moves import reload_module
    from importlib import import_module

    module_name = slop.__name__
    del sys.modules[module_name]
    import_module(module_name)

    to_reload = dict()
    loaded = set()
    for k, sub_module in sys.modules.items():
        if sub_module and sub_module.__name__ not in loaded and \
                any(k.startswith(module) for module in [slop.__name__, vrak.__name__, smks_studio.vrak.__name__]):
            to_reload[sub_module.__name__] = dir(sub_module)
            loaded.add(sub_module.__name__)

    for sub_module in to_reload:
        del sys.modules[sub_module]
    for sub_module, attributes in to_reload.items():
        if sub_module not in sys.modules.keys():
            module = import_module(sub_module)
            reload_module(module)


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
