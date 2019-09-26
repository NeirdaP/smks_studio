from __future__ import print_function


class WriteTee(object):

    def __init__(self, fh, orig, prefix=''):
        super(WriteTee, self).__init__()
        self._fh = fh
        self._orig = orig
        self._prefix = prefix

    def write(self, text):
        text = text.replace('\n', '\n'+self._prefix)
        self._fh.write(text)
        self._fh.flush()
        self._orig.write(text)

    def flush(self):
        self._fh.flush()
        self._orig.flush()


if __name__ == '__main__':
    import sys
    import os
    import logging

    from smks_studio.flow.organ.utils.python.install_env import install_python_environment

    logging.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_python_environment()

    from worker import execute_job

    args = sys.argv[1:]
    client_action_oid = args[0]
    return_code = execute_job(client_action_oid)
    exit(return_code)

