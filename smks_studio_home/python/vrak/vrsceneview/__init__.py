'''


'''

from .gui.qt import QtWidgets

from .gui.widgets.main_window import MainWindow

def main(pyvrscene):
    app = QtWidgets.QApplication([])
    mw = MainWindow()
    mw.show()
    
    if pyvrscene:
        mw.load_pyvrscene(pyvrscene)
    else:
        mw.load_scene()

    app.exec_()