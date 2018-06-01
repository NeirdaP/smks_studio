
#NB: this must be done before anything else:
try:
    import maya.standalone; maya.standalone.initialize()
except:
    print '--------- ERROR Initializing MAYA ---------'
    import traceback
    traceback.print_exc()
    print '-------------------------------------------'
    raise Exception('Error Initializing Maya. Did you use mayapy.exe?!?')


import os

from kabaret.app.session import KabaretSession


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

class ActionCall(object):

    def __init__(self, client_action_proxy, name):
        super(ActionCall, self).__init__()
        self._client_action_proxy = client_action_proxy
        self._name = name

    def __call__(self, *args, **kwargs):
        return self._client_action_proxy._call(self._name, args, kwargs)

class ActionProxy(object):

    def __init__(self, worker):
        super(ActionProxy, self).__init__()
        self._worker = worker

    def __getattr__(self, name):
        return ActionCall(self, name)

    def _call(self, name, args, kwargs):
        return self._worker._action_sync_call(name, args, kwargs)

class WorkerSession(KabaretSession):

    def __init__(self, job_oid):
        super(WorkerSession, self).__init__('OrganWorker')

        self.cmds.Cluster.connect_from_env()

        self._orig_stdout = None
        self._stdout = None

        self._orig_stderr = None
        self._stderr = None

        self._log_filename = None
        self._log_fh = None

        self.job_oid = job_oid

        self.action = ActionProxy(self)

        self.execute_job()

    def execute_job(self):
        print '#########'
        print '#########'
        print '######### EXECUTING CLIENT ACTION OBJECT', self.job_oid
        self.job = self.get_actor('Flow').get_object(self.job_oid)
        script = self.job.get_script()
        print '++++++++ SCRIPT:'
        print script
        print '++++++++++++++++'

        self.job.start()

        namespace = dict(worker=self)

        # execute the script
        try:
            exec(script, namespace, namespace)
        except Exception, err:
            import traceback
            print '----------- CLIENT ACTION ERROR TRACE --------------'
            traceback.print_exc()
            print '-------------------------------------------------'
            print 'logging error in client action:', str(err)
            self.job.on_error(str(err))
        else:
            self.job.finish()

        # mark the job done so that client can stop ticking.
        self.close_log()

    def _action_no_result_call(self, method_name, args=(), kwargs={}):
        getattr(self.job, method_name)(*args)

    def _action_sync_call(self, method_name, args=(), kwargs={}):
        return getattr(self.job, method_name)(*args)

    def set_log_filename(self, filename):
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

    def close_log(self):
        sys.stdout = self._orig_stdout
        self._stdout = None

        sys.stderr = self._orig_stderr
        self._stderr = None

        self._log_fh.close()
        self._log_fh = None

    def message(self, message):
        print 'MESSAGE:', message
        self.job.show_message(message)

    def set_progress(self, step, nb_step, message):
        print 'PROGRESS: %s/%s %s' % (step, nb_step, message)
        self.job.set_progress(step, nb_step, message)

    def log_error(self, message):
        print 'ERROR:', message
        self.job.on_error(message)


if __name__ == '__main__':
    import sys

    args = sys.argv[1:]
    client_action_oid = args[0]
    WorkerSession(client_action_oid)

