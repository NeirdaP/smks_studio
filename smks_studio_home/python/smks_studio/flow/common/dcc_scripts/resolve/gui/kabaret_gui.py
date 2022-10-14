class ResolveWindowManager(object):

    def __init__(self, session):
        super(object, self).__init__()
        self.session = session

    def find_main_window(self):
        return None

    def dock_closed(self, dock, view):
        return

    def create_docked_view_dock(self, view, hidden=False, area=None):
        return

    def install(self):
        pass


def show_kabaret_context(*args):
    from smks_studio.utils.python.install_env import install_maya_python_environment
    try:
        import kabaret
    except ImportError:
        install_maya_python_environment()

    from ..process.kabaret_session import SESSION, install_kabaret_client
    from ..utils import install_resolve_api

    try:
        import DaVinciResolveScript
    except ImportError:
        install_resolve_api()

    if not SESSION:
        session = install_kabaret_client()
    else:
        session = SESSION

    view = session.find_view("FlowView", create=True)
    if view:
        view.show()
    return view


def restart_and_show_kabaret(*args):
    import sys
    import smks_studio.flow
    from smks_studio.utils.python import rreload
    from ..process.kabaret_session import SESSION

    if SESSION:
        try:
            view = SESSION.find_view("FlowView")
        except ValueError:
            view = None
        if view:
            view.close()
            del view

        SESSION.cmds.Flow.flush_projects()
        del SESSION

        rreload(smks_studio.flow)

    return show_kabaret_context()
