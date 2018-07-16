
import sys

from kabaret.app.ui import gui

from dev_studio.icons import gui as _ # register our icons.gui resourses
from dev_studio.icons import flow as _  # register our icons.flow resourses


class MyStudioGUISession(gui.KabaretStandaloneGUISession):
    
    pass


if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, password, debug, remaining_args \
        = MyStudioGUISession.parse_command_line_args(argv)
    session = MyStudioGUISession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()
