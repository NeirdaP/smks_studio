from __future__ import print_function

import sys, os
import signal

from kabaret.app.session import KabaretSession


class CancelException(Exception):
    pass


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


class WorkerSession(KabaretSession):

    def __init__(self, job_oid, name):
        super(WorkerSession, self).__init__(name)
        self.cmds.Cluster.connect_from_env()

        self.job = None
        self.action = None

        self.job_oid = job_oid

        for sig in (signal.SIGABRT, signal.SIGTERM):
            signal.signal(sig, self.cancel)

    def cancel(self):
        self.job.stop()
        if self.job.is_running():
            self.job.cancel()

    def execute_job(self):
        print('######### EXECUTING CLIENT ACTION OBJECT', self.job_oid)
        self.job = self.get_actor('Flow').get_object(self.job_oid)
        self.action = self.job  # needed by legacy job implementation (we renamed it to self.job)

        # execute the script
        if self.job.should_stop():
            self.job.cancel()
            return

        try:
            script = self.job.get_script()
            self.job.run()
            namespace = dict(worker=self)
            exec (script, namespace, namespace)
        except CancelException:
            self.cancel()
        except Exception as err:
            import traceback
            import time

            print('----------- CLIENT ACTION ERROR TRACE --------------')
            traceback.print_exc()
            print('-------------------------------------------------')
            print('logging error in client action:', str(err))
            self.job.on_error(err.message.encode('utf-8') + '\n' + '*' * 10
                              + '\n\nInternal:\n' + unicode(traceback.format_exc()).encode('utf-8'))
            for i in range(10):
                sys.stderr.write('.')
                time.sleep(1)
        else:
            self.job.finish()
        self.job.final()
        print('######### JOB END')

    def message(self, message):
        if self.job.should_stop():
            raise CancelException()
        print('MESSAGE:', message)
        self.job.show_message(message)

    def set_progress(self, step, nb_step, message):
        if self.job.should_stop():
            raise CancelException()
        print('PROGRESS: %s/%s %s' % (step, nb_step, message))
        self.job.set_progress(step, nb_step, message)

    def log_error(self, message, *args, **kwargs):
        print('ERROR:', message)
        self.job.on_error(message)


def execute_job(job_oid, name='OrganWorker'):
    return_code = 0
    try:
        WorkerSession(job_oid, name).execute_job()
    except Exception as err:
        import traceback
        print('----------- Error occurred while executing %s --------------' % __file__)
        traceback.print_exc()
        print('------------------------------------------------------------' + '-' * len(__file__))
        return_code = -1
    return return_code
