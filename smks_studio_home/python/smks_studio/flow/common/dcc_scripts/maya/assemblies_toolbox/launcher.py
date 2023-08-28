from qtpy import QtCore, QtGui, QtWidgets

# Interface Import
from . import view
from . import controller
from .maya_functions import find_main_window

VIEW = None  # type: None|view.ViewInterface


def run(assembly_controller=None):
    global VIEW

    if not assembly_controller:
        assembly_controller = controller.MayaAssemblyController()

    main_window = find_main_window()

    # Close the window if already opened
    if VIEW:
        VIEW.close()
        VIEW.deleteLater()

    # Create an instance of ViewInterface from view.py
    VIEW = view.ViewInterface(assembly_controller, main_window)

    # Display
    VIEW.show()
