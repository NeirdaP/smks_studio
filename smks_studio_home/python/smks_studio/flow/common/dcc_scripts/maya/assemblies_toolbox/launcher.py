from qtpy import QtCore, QtGui, QtWidgets

# Interface Import
from . import view
from . import controller
from smks_studio.flow.common.dcc_scripts.maya.gui import find_main_window


def run(assembly_controller=None):
    global PROCVIEW

    if not assembly_controller:
        assembly_controller = controller.MayaAssemblyController()

    main_window = find_main_window()

    # Close the window if already opened
    if 'PROCVIEW' in globals():
        PROCVIEW.close()

    # Create an instance of ViewInterface from view.py
    PROCVIEW = view.ViewInterface(assembly_controller, main_window)

    # Display
    PROCVIEW.show()
