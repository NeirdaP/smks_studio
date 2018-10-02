import sys
import getpass

from qtpy import QtCore

from kabaret import flow

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot
from kabaret.app.actors.flow.actor import Flow
from kabaret.app.ui import gui
from kabaret.script_view import ScriptView

from smks_studio.news_feed import NewsUtils, can_edit

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses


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
        type_name = self.main_window_manager.register_view_type(ScriptView)
        self.main_window_manager.add_view(type_name, visible=False, area=QtCore.Qt.RightDockWidgetArea)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        Flow(self, CustomHomeRootType=SmksHomeRoot)

if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, password, debug, remaining_args \
        = SmksGuiSession.parse_command_line_args(argv)
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()
