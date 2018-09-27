'''







'''


import sys

# can't relative import here :/
from slop.gui.app import App
from slop.gui.widgets.main_window import MainWindow

from slop.gui import resources

def main(title='SLOP', argv=[]):
    from slop.gui.qt import QtCore, QtWidgets
    
    qt_app = QtWidgets.QApplication(argv)
    slop_app = App(resources, title=title, argv=argv)

    w = MainWindow(slop_app, parent=None, title=title)

    w.show()
    slop_app.on_gui_ready()
    
    sys.exit(qt_app.exec_())

if __name__ == '__main__':
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else 'SLOP', argv=sys.argv)