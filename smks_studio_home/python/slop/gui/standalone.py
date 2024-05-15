import sys
import os
import cProfile
import io
import pstats
import getpass
import time


def main(title='SLOP', argv=[]):
    from slop.gui.app import App
    from slop.gui.widgets.main_window import MainWindow
    from slop.gui.qt import QtWidgets
    from slop.gui import resources

    debug = '-debug' in argv

    if debug:
        pr = cProfile.Profile()
        pr.enable()

    qt_app = QtWidgets.QApplication(sys.argv)
    slop_app = App(resources, title=title, argv=argv)

    w = MainWindow(slop_app, parent=None, title=title)

    w.show()
    slop_app.on_gui_ready()

    return_value = qt_app.exec_()

    if debug:
        pr.disable()
        try:
            os.makedirs("./.profiling")
        except OSError:
            pass
    s = io.StringIO()
    try:
        from pstats import SortKey
    except ImportError:
        pass
    else:
        if debug:
            sortby = SortKey.CUMULATIVE
            ps = pstats.Stats(pr, stream=s).sort_stats(sortby)
            ps.print_stats()
            profile_file = os.path.join("./.profiling", "vrak_%s_%s_.log" % (getpass.getuser().lower(), int(time.time())))
            with open(profile_file, 'w') as fd:
                fd.write(s.getvalue())
    sys.exit(return_value)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'SLOP', argv=sys.argv)
