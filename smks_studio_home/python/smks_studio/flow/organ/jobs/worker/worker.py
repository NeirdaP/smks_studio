from __future__ import print_function

import os
from six import text_type as unicode
import logging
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
        import time
        text = text.replace('\n', '\n'+self._prefix)
        self._fh.write(text)
        self._fh.flush()
        self._orig.write(text)
        time.sleep(0.01)

    def flush(self):
        self._fh.flush()
        self._orig.flush()


class WorkerSession(KabaretSession):

    def __init__(self, job_oid, name):
        super(WorkerSession, self).__init__(name)
        self.cmds.Cluster.connect_from_env()

        self._orig_stdout = None
        self._stdout = None

        self._orig_stderr = None
        self._stderr = None

        self._log_filename = None
        self._log_fh = None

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
        import sys

        logging.debug('######### EXECUTING CLIENT ACTION OBJECT', self.job_oid)
        self.job = self.get_actor('Flow').get_object(self.job_oid)
        self.action = self.job  # needed by legacy job implementation (we renamed it to self.job)

        # execute the script
        if self.job.should_stop():
            self.job.cancel()
            return

        try:
            script = self.job.get_script()
            self.job.start()
            namespace = dict(worker=self)
            exec (script, namespace, namespace)
        except CancelException:
            self.cancel()
        except Exception as err:
            import traceback
            import time

            logging.debug('----------- CLIENT ACTION ERROR TRACE --------------')
            traceback.print_exc()
            logging.debug('-------------------------------------------------')
            logging.debug('logging error in client action:', str(err))
            self.job.on_error(unicode(err) + '\n' + '*' * 10
                              + '\n\nInternal:\n' + unicode(traceback.format_exc()))
            for i in range(10):
                sys.stderr.write('.')
                time.sleep(1)
        else:
            self.job.finish()
        self.job.final()
        self.close_log()
        logging.debug('######### JOB END')

    def set_log_filename(self, filename):
        import sys
        import logging

        if self._log_fh is not None:
            self.close_log()

        dir = os.path.dirname(filename)
        if not os.path.exists(dir):
            os.makedirs(dir)

        self._log_filename = filename
        self._log_fh = open(self._log_filename, 'w')

        self._orig_stdout = sys.stdout
        self._stdout = WriteTee(self._log_fh, self._orig_stdout)
        sys.stdout = self._stdout

        self._orig_stderr = sys.stderr
        self._stderr = WriteTee(self._log_fh, self._orig_stderr, 'ERROR: ')
        sys.stderr = self._stderr

        handler = logging.StreamHandler(self._log_fh)
        handler.setLevel(logging.INFO)
        self.logger.addHandler(handler)
        sys.stdout.write("Start LOGGING\n")
        self.message("Start LOGGING %r\n" % self._log_filename)

    def close_log(self):
        import sys

        if not self._log_fh:
            return
        sys.stdout.write("End LOGGING\n")
        sys.stdout = self._orig_stdout
        self._log_fh.flush()
        self._log_fh.close()
        self._log_fh = None
        self._stdout = None

    def message(self, message):
        if self.job.should_stop():
            raise CancelException()
        self.logger.info('MESSAGE: %s', message)
        self.job.show_message(message)

    def set_progress(self, step, nb_step, message):
        if self.job.should_stop():
            raise CancelException()
        self.logger.info('PROGRESS: %s/%s %s' % (step, nb_step, message))
        self.job.set_progress(step, nb_step, message)

    def log_error(self, message, *args, **kwargs):
        self.logger.error('ERROR:', message)
        if self.job:
            self.job.on_error(message)


def execute_job(job_oid, name='OrganWorker'):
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
