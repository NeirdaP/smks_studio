"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
import logging
import sys

if __name__ == '__main__':
    import json
    import smks_studio
    from smks_studio.utils.python.install_env import install_standalone_python_environment

    print(smks_studio)

    oid = sys.argv[1]
    args = json.loads(sys.argv[2])
    kwargs = dict()
    if type(args) is dict:
        kwargs = args
        args = list()

    try:
        import gazu  # check if we can import smks_studio dependencies
        import kabaret.flow_button_pages
    except ImportError:  # if not install virtual env smks_env
        install_standalone_python_environment(gui=False)

    from kabaret.app.session import KabaretSession

    class BashKabaretSession(KabaretSession):

        def __init__(self):
            super(BashKabaretSession, self).__init__("Bash_Session_[{}]".format(oid), True)

        def start(self):
            smks_logger = logging.getLogger('kabaret.smks_studio')
            time_formatter = logging.Formatter("%(asctime)-15s " + self.session_uid() + " :\n%(message)s\n")
            smks_logger.setLevel(logging.DEBUG)

            log_handler = logging.StreamHandler(sys.stdout)
            log_handler.setFormatter(time_formatter)
            smks_logger.addHandler(self.default_log_handler)

            return session.cmds.Flow.call(oid, method, args, kwargs)

        def _create_actors(self):
            from smks_kabaret.flow.actors import SmksFlow
            from smks_kabaret.flow.cluster import ClusterWithCredentials

            SmksFlow(self)
            ClusterWithCredentials(self)


    session = BashKabaretSession()
    session.cmds.Cluster.supa_connect_from_env()

    oid, method = oid.rsplit('/', 1)

    session.logger.info("Flow.call {}.{} (args: {}, kwargs: {})".format(
        oid, method, args, kwargs
    ))

    result = session.start()
    session.logger.info("Flow.call {}.{} ENDED with result: ".format(
        oid, method, result
    ))
