"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import sys

if __name__ == '__main__':
    import json
    from smks_studio.utils.python.install_env import install_python_environment

    oid = sys.argv[1]
    args = json.loads(sys.argv[2])
    kwargs = dict()

    try:
        import kabaret
        import gazu
    except ImportError:
        install_python_environment()

    from kabaret.app.session import KabaretSession
    from qtpy import QtCore

    from kabaret.flow_button_pages import button_home

    class BashKabaretSession(KabaretSession):
        def _create_actors(self):
            from smks_kabaret.flow.actors import SmksFlow
            SmksFlow(self)

    session = BashKabaretSession("Kabaret_Executor")
    session.cmds.Cluster.connect_from_env()
    app = QtCore.QCoreApplication(sys.argv)

    oid, method = oid.rsplit('/', 1)
    print("EXECUTE {}.{} with args: {} and kwargs: {}".format(
        oid, method, args, kwargs
    ))
    session.cmds.Flow.call(oid, method, args, kwargs)


