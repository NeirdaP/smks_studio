import sys


def main(title='SLOP', argv=[]):
    from slop.gui.app import App
    from slop.gui.widgets.main_window import MainWindow
    from slop.gui.qt import QtWidgets
    from slop.gui import resources

    qt_app = QtWidgets.QApplication(sys.argv)
    slop_app = App(resources, title=title, argv=argv)

    w = MainWindow(slop_app, parent=None, title=title)

    w.show()
    slop_app.on_gui_ready()
    
    sys.exit(qt_app.exec_())


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'SLOP', argv=sys.argv)
