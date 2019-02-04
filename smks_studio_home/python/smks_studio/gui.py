import sys
import getpass
import traceback

from qtpy import QtCore

from kabaret import flow

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot
from kabaret.app.actors.flow.actor import Flow
from kabaret.app.ui import gui
from kabaret.app.ui.gui.widgets.session_toolbar import SessionToolBar
from kabaret.script_view import ScriptView

from smks_studio.news_feed import NewsUtils, can_edit

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses


try:
    from kabaret.jobs import jobs_view
    from kabaret.jobs import jobs_actor
except ImportError:
    got_jobs = False
    print '!!!!!! COULD NOT IMPORT kabaret.jobs !!!!!!!!'
else:
    got_jobs = True

try:
    from kabaret.ingrid import ingrid_view
except ImportError:
    got_ingrid = False
    print '!!!!!! COULD NOT IMPORT kabaret.ingrid !!!!!!!!'
else:
    got_ingrid = True


class SmksHome(Home):

    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser())
    projects = Home.projects
    sep = flow.Separator()
    news = flow.Computed().ui(editor="label", label='')
    sep2 = flow.Separator()
    news_utils = flow.Child(NewsUtils).ui(hidden=not can_edit())

    def compute_child_value(self, child_value):
        if child_value is self.news:
            self.news.set(self.news_utils._read_news())
        else:
            return super(SmksHome, self).compute_child_value(child_value)


class SmksHomeRoot(AbstractHomeRoot):
    Home = flow.Child(SmksHome)


class SmksGuiSession(gui.KabaretStandaloneGUISession):

    def register_view_types(self):
        super(SmksGuiSession, self).register_view_types()

        type_name = self.main_window_manager.register_view_type(SessionToolBar)
        self.main_window_manager.add_view(type_name)

        type_name = self.main_window_manager.register_view_type(ScriptView)
        self.main_window_manager.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

        if got_jobs:
            type_name = self.register_view_type(jobs_view.JobsView)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

        if got_ingrid:
            type_name = self.register_view_type(ingrid_view.InGridView)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        Flow(self, CustomHomeRootType=SmksHomeRoot)

        if got_jobs:
            jobs_actor.Jobs(self)

if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, password, debug, remaining_args \
        = SmksGuiSession.parse_command_line_args(argv)
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()
