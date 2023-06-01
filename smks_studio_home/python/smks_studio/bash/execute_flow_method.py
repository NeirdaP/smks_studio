"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import sys

if __name__ == '__main__':
    import json
    import smks_studio
    from smks_studio.utils.python.install_env import install_python_environment

    print(smks_studio)

    oid = sys.argv[1]
    args = json.loads(sys.argv[2])
    kwargs = dict()
    if type(args) is dict:
        kwargs = args
        args = list()

    try:
        import gazu  # check if we can import smks_studio dependencies
    except ImportError:  # if not install virtual env smks_env
        install_python_environment()

    from kabaret.app.session import KabaretSession
    from qtpy import QtCore


    class BashKabaretSession(KabaretSession):
        def _create_actors(self):
            from smks_kabaret.flow.actors import SmksFlow
            SmksFlow(self)


    session = BashKabaretSession("Kabaret_Executor")
    session.cmds.Cluster.connect_from_env()
    app = QtCore.QCoreApplication(sys.argv)

    oid, method = oid.rsplit('/', 1)

    print("smks_studio.bash.execute_flow_method - INFO: Flow.call {}.{} (args: {}, kwargs: {})".format(
        oid, method, args, kwargs
    ))

    session.cmds.Flow.call(oid, method, args, kwargs)
