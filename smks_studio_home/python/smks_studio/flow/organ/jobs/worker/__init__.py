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


def execute_job(job_oid, name='OrganWorker'):
    return_code = 0
    try:
        from organ_worker import WorkerSession
        WorkerSession(job_oid, name).execute_job()
    except Exception as err:
        import traceback
        print('----------- Error occurred while executing %s --------------' % __file__)
        traceback.print_exc()
        print('------------------------------------------------------------' + '-' * len(__file__))
        return_code = -1
    return return_code
