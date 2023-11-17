import sys

from .app import SmksGuiSession, run_session

if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, username, password, debug, remaining_args \
        = SmksGuiSession.parse_command_line_args(argv)
    run_session(session_name, host, port, cluster_name, db, username, password, debug)
