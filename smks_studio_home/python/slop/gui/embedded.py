'''



'''

MAIN_WIN = None

# can't relative import here :/


def show(title='SLOP', parent=None, argv=None):
    from slop.gui import app
    from slop.gui.widgets import main_window

    from slop.gui import resources

    global MAIN_WIN
    
    if MAIN_WIN is None:
        slop_gui_app = app.App(resources, title=title, argv=argv)

        MAIN_WIN = main_window.MainWindow(slop_gui_app, parent, title)
        MAIN_WIN.show()
        slop_gui_app.on_gui_ready()
    else:
        MAIN_WIN.show()
        MAIN_WIN.activateWindow()

    return MAIN_WIN.app

