import os

from kabaret import flow

from smks_studio.flow.common.file import find_path
from smks_studio.flow.common.action.edit_action import TextEditorsAction


class LocalJobLogEditAction(TextEditorsAction):

    _job = flow.Parent()

    def _get_edited_path(self, button):
        return self._job.log_filename.get()


class Job(flow.Object):
    """
    Subclass this and implement the get_log_filename() and _build_script() methods.
    (and _get_worker_client_executable too)
    """
    ICON = 'job'

    WAIT_STATUS, ERROR_STATUS, WIP_STATUS, DONE_STATUS, CANCELLED_STATUS = "WAIT", "ERROR", "WIP", "DONE", "CANCELLED"
    _parent = flow.Parent()

    timestamp = flow.Param(0).ui(editor='datetime').ui(editable=False)
    user = flow.Param(None).ui(editable=False)
    status = flow.Param(WAIT_STATUS).ui(editable=False)
    progress = flow.Param(0).ui(editor='percent').ui(editable=False)
    message = flow.Param('').ui(editor='textarea', wrap=False).ui(editable=False)

    log_filename = flow.Computed()
    open_log = flow.Child(LocalJobLogEditAction)

    _should_stop = flow.Param(False).ui(editor='bool')

    def __init__(self, parent, name):
        super(Job, self).__init__(parent, name)

        if not self.user.get():
            self.sign()

    def sign(self):
        import time
        import getpass

        timestamp = time.time()
        user = getpass.getuser()

        self.user.set(user)
        self.timestamp.set(timestamp)

    def compute_child_value(self, child_value):
        if child_value == self.log_filename:
            self.log_filename.set(self.get_log_filename())

    def start(self, asynchronous=True, executable=None, worker_module=None):
        from .worker import worker
        import subprocess
        import sys

        stdout = open(self.get_log_filename())
        if not executable:
            executable = sys.executable
        if not worker_module:
            worker_module = worker

        command_args = [executable, '-m', worker_module.__name__, self.oid()]
        if asynchronous:
            subprocess.Popen(command_args, shell=True, stdout=stdout, stderr=subprocess.STDOUT)
        else:
            subprocess.check_call(command_args, stdout=stdout, stderr=subprocess.STDOUT)

    def run(self):
        raise NotImplementedError()

    def get_log_filename(self):
        import datetime
        time_str = datetime.datetime.now().strftime('%Y_%m_%d_%Hh%M_%S')

        directory = os.path.join(find_path(self._parent), '.logs')
        filename = '%s_%s.log' % (self.__class__.__name__, time_str)
        return os.path.join(directory, filename)

    def should_stop(self):
        return self._should_stop.get()

    def is_running(self):
        return self.status.get() == self.WIP_STATUS

    def show_message(self, message):
        '''
        This will be called by the worker to show a message here
        '''
        self.message.set(message)

    def set_progress(self, step, nb_step, message):
        '''
        This will be called by the worker to show the progression.
        '''
        self.status.set(self.WIP_STATUS)
        self.message.set('%s/%s %s' % (step, nb_step, message))
        self.progress.set((step * 100.0) / nb_step)

    def on_error(self, message):
        '''
        This will be called by the worker if an exception is raised by the job script.
        '''
        self.status.set(self.ERROR_STATUS)
        self.message.set('Error: %s' % (message,))

    def finish(self):
        '''
        This will be called by the worker if the job script ran w/o error.
        '''
        self.status.set(self.DONE_STATUS)
        self.progress.set(100)
        self.message.set('Job Finished without error.')

    def cancel(self):
        '''
        This will be called by the worker if the job has been cancelled
        '''
        self.status.set(self.CANCELLED_STATUS)
        self.message.set('Job has been cancelled.')

    def final(self):
        '''
        This will be called at the very end whatever the job state (normal end, error, cancel, ...)
        '''
        import json

        if self.user.get():
            self.root().session().publish(message=json.dumps(dict(
                user=self.user.get(),
                content="The job %s:%s ended with status %s" % (self._parent.name(), self.name(), self.status.get())
            )))

    def stop(self):
        self._should_stop.set(True)
