import sys
import getpass

from qtpy import QtCore

from kabaret import flow

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot
from kabaret.app.actors.flow.actor import Flow
from kabaret.app.ui import gui
from kabaret.script_view import ScriptView

from smks_studio.flow.organ.action.edit_action import TextEditorsAction

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses


class EditNewsAction(TextEditorsAction):

    OK, CANCEL = 'Ok', 'Cancel'

    def _get_edited_path(self, button):
        return 'L:\\NEWS\\news.html'

    def can_edit(self):
        return getpass.getuser() in ('firegreen', 'dee', 'safran', 'mranchon')

    def get_buttons(self):
        if not self.can_edit():
            self.message.set("<font color='red'>You're not allow to edit this... Fucking dummy... !</font>")
            return [self.CANCEL]
        return super(EditNewsAction, self).get_buttons()

    def run(self, button):
        if button != self.CANCEL:
            return super(EditNewsAction, self).run(button)


class SmksHome(Home):

    NEWS_FILE = 'L:\\NEWS\\news.html'
    STYLE_FILE = 'L:\\NEWS\\style\\news.css'

    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser())
    projects = Home.projects
    news = flow.Computed().ui(editor="textarea", label='', html=True, editable=False, default_height=300)
    edit_news = flow.Child(EditNewsAction).ui(hidden=True)

    def compute_child_value(self, child_value):
        if child_value is self.news:
            with open(self.STYLE_FILE) as style_file:
                with open(self.NEWS_FILE) as news_file:
                    self.news.set("<style>%s</style>"
                                  "<h3 id='title'>News:</h3>"
                                  "<div id='body'>%s</div>" % (style_file.read(),news_file.read()))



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
