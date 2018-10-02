import sys, os
import fnmatch
import getpass
import time

from qtpy import QtCore

from kabaret import flow

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot
from kabaret.app.actors.flow.actor import Flow
from kabaret.app.ui import gui
from kabaret.script_view import ScriptView

from smks_studio.flow.organ.action.edit_action import TextEditorsAction, ExploreEditAction

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses


class EditNewsAction(TextEditorsAction):

    OK, CANCEL = 'Ok', 'Cancel'

    def _get_edited_path(self, button):
        for file in sorted(os.listdir(SmksHome.NEWS_FOLDER), reverse=True):
            if fnmatch.fnmatch(file, "*.html"):
                return os.path.join(SmksHome.NEWS_FOLDER, file)
        return None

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


class AddNewsAction(EditNewsAction):

    def _get_edited_path(self, button):
        return os.path.join(SmksHome.NEWS_FOLDER, time.strftime("%d_%m_%y.html"))

    def run(self, button):
        if button != self.CANCEL:
            if not os.path.exists(self._get_edited_path(button)):
                with open(self._get_edited_path(button), 'w') as fd:
                    fd.write(
                        """
                        <!--
                        README:
                        This is a comment, everything between <!-- and -> are not evaluated (not displayed)
                        You have some utils here for adding your news 
                        
                        list element
                        <li>
                            ...
                        </li>
                        
                        bold
                        <b>Bold</b>
                        
                        italic
                        <i>Italic</i>
                        
                        underline
                        <u>Underline</u>
                        
                        colored
                        <font color='red'>red</font>
                        
                        title
                        <div class="title">title</div> or <h2>title of level 2</h2>
                        -->
                        <li>
                            <div class="title">
                                News Title
                            </div>
                            <div class="content">
                                <p>
                                    Amazing ! You will be impressed by this news !!
                                </p>
                                <p>
                                    <img src="L:/NEWS/img/wow.jpg" width="100"/>
                                </p>
                            </div>
                        </li>
                        """
                    )
            return super(EditNewsAction, self).run(button)

class OpenNewsAction(ExploreEditAction):

    def _get_edited_path(self, button):
        return SmksHome.NEWS_FOLDER


class SmksHome(Home):

    NEWS_FOLDER = 'L:\\NEWS'
    STYLE_FILE = 'L:\\NEWS\\style\\news.css'
    NEWS_COUNT = 10

    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser())
    projects = Home.projects
    _sep = flow.Separator()
    news = flow.Computed().ui(editor="label", label='')
    open_news = flow.Child(OpenNewsAction).ui(hidden=True)
    add_news = flow.Child(AddNewsAction).ui(hidden=True)
    edit_last_news = flow.Child(EditNewsAction).ui(hidden=True)


    def _read_news(self):
        content = ""
        with open(self.STYLE_FILE) as style_file:
            content = content + "<style>%s</style>" % style_file.read()
        content = content + "<h2 id='title'>News:</h2><div id='body'><ul id='feed'>"
        for i, file in enumerate(sorted(os.listdir(self.NEWS_FOLDER), reverse=True)):
            if i > self.NEWS_COUNT:
                break
            if fnmatch.fnmatch(file, "*.html"):
                with open(os.path.join(self.NEWS_FOLDER, file)) as fd:
                    content = content + \
                              "<li><h3>%s:</h3><ul>%s</ul></li>" % (file.split('.')[0].replace('_', '/'), fd.read())
        content = content + "</ul></div>"
        return content

    def compute_child_value(self, child_value):
        if child_value is self.news:
            self.news.set(self._read_news())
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
