"""This module run a configured session of Kabaret GUI

Usage
++++++
``python -m smks_studio.gui [<PRESET>]``

The default configuration run a session:

* connected with the server **192.168.1.215:6379**
* using the database **0**
* using the **"SMKS"** cluster
* with the session name **"Supamonks"**

**Options**

* PRESET: name of the preset to use. Available presets:

   * BETA: define debug flag and set session name to "TEST_BETA"

.. moduleauthor:: Damien "Dee" Coureau <dee_mail>


"""

import sys
import getpass
import traceback

from qtpy import QtCore

from kabaret import flow

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot, ProjectsMap, CreateProjectAction
from kabaret.app.actors.flow.actor import Flow
from kabaret.app.ui import gui
from kabaret.app.ui.gui.widgets.session_toolbar import SessionToolBar
from kabaret.script_view import ScriptView
from kabaret.app import resources

from smks_studio.news_feed import NewsUtils, can_edit

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses

__SMKS_DOC__ = \
"""
Launcher of SMKS Studio
"""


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


class CreateOrganProjectAction(CreateProjectAction):

    project_type = flow.Param('smks_studio.flow.organ.project.OrganProject').ui(editable=False)

class OrganProjectMap(ProjectsMap):

    create_organ_project = flow.Child(CreateOrganProjectAction)


class SmksHome(Home):

    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser())
    projects = flow.Child(OrganProjectMap)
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


class SmksSessionToolBar(SessionToolBar):

    SUPA_NETWORK = "https://sites.google.com/supamonks.com/supageneral?pli=1&authuser=1"
    
    def __init__(self, *args, **kwargs):
        from qtpy import QtWidgets, QtCore

        super(SmksSessionToolBar, self).__init__(*args, **kwargs)
        self.supa_network_btn = QtWidgets.QPushButton(self)
        icon = resources.get_icon(('icons.gui', 'supa_network'))
        self.supa_network_btn.setMinimumSize(30, 30)

        actions = self.actions()
        sep_action = self.insertSeparator(actions[4])
        self.insertWidget(sep_action, self.supa_network_btn)

        self.supa_network_btn.resize(30, 30)
        self.supa_network_btn.setIcon(icon)
        self.supa_network_btn.setIconSize(icon.actualSize(self.supa_network_btn.size()))
        self.supa_network_btn.clicked.connect(self.open_supa_network)

    @classmethod
    def open_supa_network(cls):
        import webbrowser
        webbrowser.open(cls.SUPA_NETWORK)


class SmksGuiSession(gui.KabaretStandaloneGUISession):

    def register_view_types(self):
        super(SmksGuiSession, self).register_view_types()

        type_name = self.register_view_type(SmksSessionToolBar)
        self.add_view(type_name)

        type_name = self.register_view_type(ScriptView)
        self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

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


def configuration_from_preset(preset_name):
    host = "192.168.1.215"
    port = "6379"
    cluster = "SMKS"
    session = "Supamonks"
    password = None
    database = '0'
    debug = False

    if preset_name == 'BETA':
        debug = True
        session = "TEST_BETA"

    return session, host, port, cluster, database, password, debug


def run_session(session_name, host, port, cluster_name, db, password, debug):
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()


if __name__ == '__main__':
    argv = sys.argv[1:]
    session_name, host, port, cluster_name, db, password, debug = configuration_from_preset(argv[0] if argv else '')
    run_session(session_name, host, port, cluster_name, db, password, debug)

