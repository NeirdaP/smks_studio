from kabaret.app.session import KabaretSession
from smks_kabaret.flow.cluster import ClusterWithCredentials
from smks_kabaret.flow.actors import SmksFlow

from .exception import NoSessionException

SESSION = None


def create_session(
        host,
        port,
        cluster_name,
        database,
        username,
        password,
        debug=True):

    global SESSION
    SESSION = KabaretAPISession(session_name="API", debug=debug)
    SESSION.cmds.Cluster.smksconnect(host, port, cluster_name, database, username, password)


def get_session():

    if not SESSION:
        raise NoSessionException(
            f"No kabaret session found, create a session first with "
            f"{create_session.__module__}.{create_session.__name__} "
            f"before using the API"
        )
    else:
        return SESSION


class KabaretAPISession(KabaretSession):
    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self)
        ClusterWithCredentials(self)