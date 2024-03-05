from kabaret.app.actors.cluster import Cluster, ClusterCmds


class SupaClusterCmds(ClusterCmds):
    pass


class SupaCluster(Cluster):

    def __init__(self, session):
        super().__init__(session)
        self.username = None
        self.password = None
        self.actor_name = Cluster.__name__
        session._register_actor(self)

    def get_connection_info(self):
        result = super().get_connection_info()
        result = list(result)
        result.extend([self.username, self.password])
        return result
