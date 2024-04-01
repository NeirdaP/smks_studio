from __future__ import print_function

import logging
import os
import sys
import threading
import time

from kabaret.app.session import KabaretSession
from six import text_type as unicode

from smks_kabaret.flow.actors import SmksFlow
from smks_kabaret.flow.cluster import ClusterWithCredentials
from smks_studio.flow.common.jobs.local_job import AbortedError


class WriteTee(object):

    def __init__(self, fh, orig, prefix=''):
        super(WriteTee, self).__init__()
        self._fh = fh
        self._orig = orig
        self._prefix = prefix

    def fileno(self):
        return self._orig.fileno()

    def write(self, text):
        text = text.replace('\n', '\n' + self._prefix)
        if not self._fh.closed:
            self._fh.write(text)
        self._orig.write(text)

    def writelines(self, lines):
        for line in lines:
            text = self._prefix + line
            self._fh.write(text)
            self._orig.write(text)

    def flush(self):
        self._fh.flush()
        self._orig.flush()


class JobWarningHandler(logging.Handler):

    def __init__(self, job, worker):
        super(JobWarningHandler, self).__init__()
        self._job = job
        self._worker = worker

    def emit(self, record):
        try:
            msg = self.format(record)
            self._job.show_warning(msg)
        except self._job.AbortedError:
            raise
        except Exception:
            self.handleError(record)


class WorkerSession(KabaretSession):

    def __init__(self, job_oid, name):
        try:
            import signal
        except Exception as e:
            import traceback
            traceback.print_exc()
            signal = None

        super(WorkerSession, self).__init__(name, debug=False)

        loggers = [logging.getLogger(name) for name in logging.root.manager.loggerDict]
        for logger in loggers:
            for handler in logger.handlers:
                logger.removeHandler(handler)

        self.debug_mode = True
        self.cmds.Cluster.supa_connect_from_env()

        self._orig_stdout = None
        self._stdout = None

        self._orig_stderr = None
        self._stderr = None

        self._log_filename = None
        self._log_fh = None

        self.job = None
        self.action = None

        self.job_oid = job_oid

        self.logger = logging.getLogger("kabaret.smks_studio")
        if signal:
            for sig in (signal.SIGABRT, signal.SIGTERM):
                signal.signal(sig, self.cancel)

    def cancel(self, message=""):
        self.job.cancel(message)
        raise AbortedError(self.job)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self)
        ClusterWithCredentials(self)

    def wait_for_threads(self):
        """
        Wait for running thread (escape native threads launched by Pycharm or Python itself)
        """
        THREAD_WHITE_LIST = ('main', 'pydevd',)  # Do not wait for these thread launched by pycharm or python
        for thread in threading.enumerate():
            if thread == threading.current_thread():
                continue

            wait_for_it = True
            for exc in THREAD_WHITE_LIST:
                if exc in thread.name:
                    wait_for_it = False
                    break

            if wait_for_it:
                thread.join()

    def execute_job(self):
        import sys
        import time
        import getpass
        import codecs
        from smks_studio.utils.python import profiling

        logger = logging.getLogger('kabaret')
        logger.debug('######### EXECUTING CLIENT ACTION OBJECT %s', self.job_oid)
        self.set_progress(0, 1, "Initialisation of Job")
        self.job = self.get_actor('Flow').get_object(self.job_oid)
        self.action = self.job  # needed by legacy job implementation (we renamed it to self.job)

        formatter = logging.Formatter(' %(levelname)s: %(message)s')
        warning_log = JobWarningHandler(self.job, self)
        warning_log.setLevel(logging.WARNING)
        warning_log.setFormatter(formatter)
        self.logger.addHandler(warning_log)

        # execute the script
        if self.job.should_stop():
            self.job.cancel()
            return

        try:
            script = self.job.get_script()
            self.job.start()
            namespace = globals()
            namespace['worker'] = self
            if self.cmds.Flow.current_user()["account_name"] in ('firegreen',):
                # TODO: find a better condition even if I know we will not do that
                profile_file = os.path.join("./.profiling",
                                            "%s_worker_%s_%s_.log" % (
                                                self._session_name,
                                                self.cmds.Flow.current_user()["account_name"],
                                                int(time.time())))
                with profiling(profile_file):
                    exec(script, namespace, namespace)
            else:
                exec(script, namespace, namespace)
        except AbortedError:
            self.logger.info("Aborted !")
        except Exception as err:
            import traceback
            import time
            traceback.print_exc()
            error = traceback.format_exc()

            try:
                error_msg = unicode(err)
            except UnicodeError:
                error_msg = unicode(err.message, encoding='latin-1')

            print('----------- CLIENT ACTION ERROR TRACE --------------')
            print(error)
            print('-------------------------------------------------')
            print('logging error in client action: %s' % error_msg)

            self.job.on_error(codecs.decode(error_msg.encode('ascii', 'replace')))
            for i in range(10):
                sys.stderr.write('.')
                time.sleep(1)
        else:
            self.job.finish()

        self.wait_for_threads()
        self.job.final()
        self.close_log()

    def set_log_filename(self, filename):
        import sys
        import logging

        if self._log_fh is not None:
            if self._log_filename == filename:
                return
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

        self.logger.setLevel(logging.DEBUG)

        handler = logging.StreamHandler(self._log_fh)
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(self.log_formatter)
        self.logger.addHandler(handler)

        self.message("Start LOGGING %r\n" % self._log_filename)

        if self.job:
            self.job.log_filename.set(self._log_filename)

    def close_log(self):
        import sys

        if not self._log_fh:
            return
        self.logger.debug("End LOGGING %r\n" % self._log_filename)
        sys.stdout.write("End LOGGING\n")
        sys.stdout = self._orig_stdout
        self._log_fh.close()
        self._log_fh = None
        self._stdout = None

    def message(self, *args):
        message = ' '.join((str(arg) for arg in args))
        self.logger.info('MESSAGE: %s', message)
        self.job.show_message(message)

    def warning(self, *args):
        message = ' '.join((str(arg) for arg in args))
        self.logger.warning(message)
        # logger is connected to worker.warning, skip it to avoid double calls
        # self.job.show_warning(message)

    def set_progress(self, step, nb_step, message):
        self.logger.info("PROGRESS: {}/{} {}".format(step, nb_step, message))
        if self.job:
            self.job.set_progress(step, nb_step, message)

    def set_sub_progress(self, step, nb_step, message):
        self.logger.info("PROGRESS: {}/{} {}".format(step, nb_step, message))
        if self.job:
            self.job.set_sub_progress(step, nb_step, message)

    def log_error(self, message, *args, **kwargs):
        self.logger.error(message)  # logger is connected to worker.warning, skip it to avoid double calls
        if self.job:
            self.job.on_error(message)


class FakeWorker(object):

    def __init__(self):
        super(FakeWorker, self).__init__()
        self.debug_mode = True
        self._orig_stdout = None
        self._stdout = None
        self._orig_stderr = None
        self._stderr = None
        self._log_filename = None
        self._log_fh = None

        self.logger = logging.getLogger("kabaret.smks_studio.worker")

    def cancel(self):
        pass

    def execute_job(self):
        print("This is fake worker, it does not execute any job")

    def set_log_filename(self, filename):
        import sys
        if self._log_fh is not None:
            if self._log_filename == filename:
                return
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
        self.message("Start LOGGING %r\n" % self._log_filename)

    def close_log(self):
        import sys

        if not self._log_fh:
            return
        self.logger.debug("End LOGGING %r\n" % self._log_filename)
        sys.stdout.write("End LOGGING\n")
        sys.stdout = self._orig_stdout
        self._log_fh.close()
        self._log_fh = None
        self._stdout = None

    def message(self, message):
        self.logger.info('MESSAGE: %s', message)

    def warning(self, message):
        self.logger.warning('WARNING: %s', message)

    def set_progress(self, step, nb_step, message):
        self.logger.info('PROGRESS: %s/%s %s' % (step, nb_step, message))

    def log_error(self, message, *args, **kwargs):
        self.logger.error('ERROR:', message)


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

