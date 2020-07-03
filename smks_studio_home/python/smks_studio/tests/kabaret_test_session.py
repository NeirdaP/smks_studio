import sys

from kabaret.app.session import KabaretSession


class KabaretTestSession(KabaretSession):

    def __init__(self, session_name='Test'):
        super(KabaretTestSession, self).__init__(session_name, True)

    def _on_cluster_connected(self):
        '''
        Overridden to also dispatch a 'cluster_connection' event to GUI.
        '''
        super(KabaretTestSession, self)._on_cluster_connected()
        self.dispatch_event(
            'cluster_connection',
            cluter_name=self._cluster_actor.get_cluster_name()
        )


def run_test_session(args):
    from importlib import import_module

    host = "192.168.1.215"
    port = "6379"
    cluster = "SMKS"
    session = "Supamonks"
    password = None
    database = '0'
    debug = False

    session = KabaretTestSession()
    session.cmds.Cluster.connect(host, port, cluster, database, password)
    module = args[0]
    module = import_module(module)
    return module.run_test(session, *args[1:])


if __name__ == '__main__':
    argv = sys.argv[1:]
    run_test_session(argv)
