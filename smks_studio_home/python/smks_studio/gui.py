import sys

from qtpy import QtCore

from kabaret.app.ui import gui
from kabaret.script_view import ScriptView

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses


class MyStudioGUISession(gui.KabaretStandaloneGUISession):

    def register_view_types(self):
        super(MyStudioGUISession, self).register_view_types()
        type_name = self.main_window_manager.register_view_type(ScriptView)
        self.main_window_manager.add_view(type_name, visible=False, area=QtCore.Qt.RightDockWidgetArea)


if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, password, debug, remaining_args \
        = MyStudioGUISession.parse_command_line_args(argv)
    session = MyStudioGUISession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()
