import os
import sys
import logging
from smks_studio.utils.python.install_env import install_python_environment
logging.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
install_python_environment()
from kabaret.app.session import KabaretSession
from smks_kabaret.flow.actors import SmksFlow
from smks_kabaret.flow.cluster import ClusterWithCredentials


class WorkerSession(KabaretSession):

    def __init__(self, job_oid, name):
        super(WorkerSession, self).__init__(name, debug=False)
        self.debug_mode = True
        self.cmds.Cluster.supa_connect_from_env()
        self.job = None
        self.action = None
        self.job_oid = job_oid

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self)
        ClusterWithCredentials(self)

    def execute_job(self):
        import sys

        logger = logging.getLogger('kabaret')
        logger.debug('######### EXECUTING CLIENT ACTION OBJECT %s', self.job_oid)
        self.job = self.get_actor('Flow').get_object(self.job_oid)
        self.action = self.job  # needed by legacy job implementation (we renamed it to self.job)
        self.job.submit()
        self.job.wait()


def execute_job(job_oid, name='KabaretWorker'):
    return_code = 0
    logger = logging.getLogger('kabaret.worker')
    try:
        WorkerSession(job_oid, name).execute_job()
    except Exception as err:
        import traceback
        error_msg = ['--------- Error occurred while executing %s %s ---------' % (__file__, job_oid),
                     traceback.format_exc(),
                     '--------------------------------------------------------' + '-' * len(__file__)]
        logger.error('\n'.join(error_msg))
        return_code = -1
    return return_code


if __name__ == '__main__':
    execute_job(sys.argv[1])