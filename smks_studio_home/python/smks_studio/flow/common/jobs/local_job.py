"""

HOW TO
======
.. code-block:: python

    class MyJob(LocalJob):
        param1 = flow.Param('Default Value')
        param2 = flow.Param(True)

        def get_log_filename(self):
            return '/tmp/log.tmp'

        def run_job(self, worker):
            worker.set_log_filename(log_filename)
            worker.set_progress(1, 3, 'Phase 01')
            worker.set_progress(2, 3, 'Phase 02')
            worker.action.do_something_on_the_job_object(param1=param1)
            worker.set_progress(3, 3, 'Phase 03')

        def clean():
            pass

        def final(self):
            super(MyJob, self).final()
            print("My job is done")
            self.clean()


    class RunMyJobAction(RunJobAction):

        _group = flow.Parent()

        param1 = flow.Param('Some Value')
        param2 = flow.Param(False)

        def _configure_job(self, job, button):
            job.param1.set(self.param1.get())
            job.param2.set(self.param2.get())

        def _get_jobs(self, button):
            return self._group.my_jobs

    class MyJobs(Jobs):

        @classmethod
        def mapped_type(cls):
            return MyJob

    class MyGroup(flow.Object):
        run = flow.Child(RunMyJobAction)
        my_jobs = flow.Child(MyJobs).ui(sort_by="Date", sort_order="desc", expanded=True)

"""

import datetime
import logging
import os
import subprocess
import sys
import json
import getpass

import time

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction, SmksObject, SmksMap
from smks_studio.flow.common.action.edit_action import TextEditorsAction
from smks_studio.utils import color


class LocalJobLogEditAction(TextEditorsAction):
    _job = flow.Parent()

    def _get_edited_path(self, button):
        path = self._job.log_filename.get()
        if path is None:
            return
        return path.replace('/', '\\')


class ReRunJobAction(flow.Action):
    _job = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(ReRunJobAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def run(self, button):
        if button != 'Confirm':
            return
        self._job.submit()


class StopJobAction(flow.Action):
    _job = flow.Parent()

    def get_buttons(self):
        return ['Confirm']

    def run(self, button):
        if button != 'Confirm':
            return
        self._job.stop()


class AbortedError(Exception):

    def __init__(self, job, *args):
        super(AbortedError, self).__init__(*args)
        self._job = job
        self._time = datetime.datetime.now().strftime("Export_%y_%m_%d__%H_%M")

    def __repr__(self):
        return "AbortedError(%s)" % self._job.name()

    def __str__(self):
        return "%s has been aborted at %s !" % (self._job.name(), self._time)


class LocalJob(SmksObject):
    '''
    Subclass this and implement the get_log_filename() and run_job() methods.
    (and _get_worker_client_executable too)
    '''

    ICON = "job"
    _task = flow.Parent(5)
    _parent = flow.Parent(2)
    _jobs = flow.Parent()

    REPORT_STYLE = """
        body { font-family: monospace; line-height: 1.5em; }
        h3 { margin: 0;}
        h1, h5, th { text-align: center; }
        table { margin: auto; font-family: Segoe UI; border: thin ridge grey; }
        th { background: #0046c3; color: #fff; max-width: 400px; padding: 5px 10px; }
        td { vertical-align: top; font-size: 11px; padding: 5px 20px; color: #000; }
        tr { background: #b8d1f3; }
        tr:nth-child(even) { background: #dae5f4; }
        tr:nth-child(odd) { background: #b8d1f3; }
        div.asset {
            padding: 5px 20px;
        }
        h3.maya {
            background: turquoise;
            padding: 5px;
        }
        h3.blender {
            background: orange;
            padding: 5px;
        }
        h4.valid {
            background: green;
            color: white;
            padding: 5px;
        }
        ul.warnings {
            margin-top: 0;
            background: cornsilk;
            padding: 5px;
            padding-left: 30px;
        }
    """

    WAIT_STATUS, ERROR_STATUS, WIP_STATUS, DONE_STATUS, CANCELLED_STATUS = "WAIT", "ERROR", "WIP", "DONE", "CANCELLED"

    timestamp = flow.Param(0).ui(editor='datetime').ui(editable=False)
    user = flow.Param().ui(editable=False)
    status = flow.Param(WAIT_STATUS).ui(editable=False)
    progress = flow.Param(0).ui(editor='percent').ui(editable=False)
    sub_progress = flow.Param(0).ui(editor="percent").ui(editable=False)
    message = flow.Param('').ui(editor='textarea', wrap=False).ui(editable=False)
    sub_message = flow.Param('').ui(editor='textarea', wrap=False).ui(editable=False)
    warnings = flow.OrderedStringSetParam()
    host = flow.Param('').ui(editable=False)
    pid = flow.Param(0).ui(editable=False)
    origin_pid = flow.Param(0).ui(hidden=True, editable=False)  # process which made the job

    notify_end = flow.BoolParam(True)

    log_filename = flow.Param('').ui(editable=False)
    open_log = flow.Child(LocalJobLogEditAction)

    re_run = flow.Child(ReRunJobAction).ui(hidden=True)
    stop_action = flow.Child(StopJobAction).ui(label="Stop")

    show_console = flow.Param(False).ui(editor='bool')

    # if not empty, the job will be cancelled, should contains the name of the canceller
    _should_stop = flow.Param('').ui(editable=False)
    _kill = flow.Param(False).ui(editable=False)

    def __init__(self, parent, name):
        super(LocalJob, self).__init__(parent, name)
        self._process = None

    @classmethod
    def default_subprocess_options(cls):
        popen_kwargs = dict()
        if sys.platform == "win32":
            # This hides the console window if pythonw.exe is used
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            popen_kwargs["startupinfo"] = startupinfo
        return popen_kwargs

    def title(self):
        from smks_studio.utils.python.string import titlelized
        return titlelized(self.__class__.__name__)

    def sub_title(self):
        return "from {}".format(self._parent.name())

    def get_environment_namespace(self):
        raise NotImplementedError()

    def get_environment(self):
        namespace = self.get_environment_namespace()
        return self.root().project().get_environment(namespace)

    def get_environment_dict(self):
        import re
        from .worker import worker
        import smks_studio

        logger = logging.getLogger("kabaret.smks_studio.%s" % self.__class__.__name__)
        env_namespace = self.get_environment_namespace()
        logger.debug("Using environment namespace: {}".format(env_namespace))

        environments = self.root().project().get_environment(env_namespace)
        env_dict = os.environ.copy()

        if not isinstance(environments, list):
            environments = [environments]

        for env in environments:
            if env:
                env_dict = env.get_env(self, base_environment=env_dict)

        python_path = []

        python_dir = os.path.dirname(re.__file__)
        for path in env_dict.get("PYTHONPATH", '').split(';'):
            if path not in python_dir and not 'python3' in path.lower():  # sad tweak sorry
                python_path.append(path)

        python_path.append(os.path.dirname(os.path.dirname(smks_studio.__file__)))
        python_path.append(os.path.dirname(worker.__file__))

        env_dict["PYTHONPATH"] = ';'.join(python_path)
        return env_dict

    def get_log_filename(self, new_log=False):
        """
        Get the log path to write into

        :param bool new_log: if True, create a new log file.
        """
        from smks_kabaret.utils import find_attr_in_parents

        if not new_log and self.log_filename.get():
            return self.log_filename.get()

        parent_path = find_attr_in_parents(self, "path")()
        log_path = os.path.abspath(
            parent_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        i = 0
        while os.path.isfile(log_path):
            log_path = os.path.abspath(
                parent_path + '/../.log_files/.' + self.name() + '__%d.log' % i)  # use leading '.' to avoid versioning
            i = i + 1
        self.log_filename.set(log_path)
        return log_path

    def get_script(self):
        """
        Historically implemented to send code to a WorkerSession
        you should rather implement run_job to define the Job behavior
        """
        try:
            return self._build_script()
        except Exception as err:
            self.message.set('Error building script:\n%s' % (err,))
            raise

    def should_stop(self):
        return self._should_stop.get()

    def require_stop(self):
        import getpass
        self._should_stop.set(getpass.getuser())

    def is_running(self):
        return self.status.get() == self.WIP_STATUS

    def is_ended(self):
        return self.status.get() in (
            self.DONE_STATUS, self.ERROR_STATUS, self.CANCELLED_STATUS
        )

    def _build_script(self):
        """
        Historically implemented to send code to a WorkerSession
        you should rather implement run_job to define the Job behavior
        """
        return "worker.job.run_job(worker);"

    def run_job(self, worker):
        """
        Method called in the process.
        :param worker: Kabaret Session which is running for this job
        :type worker: smks_studio.flow.common.jobs.worker.worker.WorkerSession
        """
        raise NotImplementedError()

    def start(self):
        """
        This will be called by the worker before executing the job script.
        """
        import socket

        if isinstance(self._jobs, SingleRunningJobs):
            self._jobs.lock(self)
        self.status.set(self.WIP_STATUS)
        self.message.set('')
        self.progress.set(0)
        self.host.set(socket.gethostbyname(socket.gethostname()))
        self.pid.set(os.getpid())

    def show_message(self, message):
        '''
        This will be called by the worker to show a message here
        '''
        if self.should_stop():
            raise AbortedError(self)
        self.message.set(message)

    def show_warning(self, message):
        '''
        This will be called by the worker to show a warning here
        '''
        if self.should_stop():
            raise AbortedError(self)
        self.warnings.add(message, 0)
        self.message.set(message)

    def _update_progress(self):
        import getpass
        import json

        self.root().session().publish(message=json.dumps(dict(
            user=getpass.getuser(),
            namespace="kabaret.smks_studio.%s" % self.__class__.__name__,
            content="{}\nprogress:{}".format(
                self.message.get() + self.sub_message.get(),
                self.progress.get() + self.sub_progress.get()
            )
        )))

    def set_progress(self, step, nb_step, message):
        """
        This will be called by the worker to show the progression.
        """
        if self.should_stop():
            raise AbortedError(self)

        self.status.set(self.WIP_STATUS)
        self.message.set("{}/{} {}".format(step, nb_step, message))
        progress = (step * 100.0) / nb_step
        self.progress.set(progress)
        self.root().session().publish(message=json.dumps(dict(
            user=getpass.getuser(),
            namespace="kabaret.smks_studio.%s" % self.__class__.__name__,
            content="%s\nprogress:%r" % (message, progress),
            origin_pid=self.origin_pid.get()
        )))

    def set_sub_progress(self, step, nb_step, message):
        """
        This will be called by the worker to show the sub progression.
        """

        if self.should_stop():
            raise self.AbortedError(self)
        self.status.set(self.WIP_STATUS)
        self.sub_message.set("{}/{} {}".format(step, nb_step, message))
        progress = (step * 100.0) / nb_step
        self.sub_progress.set(progress)
        self._update_progress()

    def watch_progress(self, worker, progression, message):
        """
        progress visitor
        """
        worker.set_progress(progression, 100, message)

    def on_error(self, message):
        '''
        This will be called by the worker if an exception is raised by the job script.
        '''
        if not self.is_running():
            return
        self.status.set(self.ERROR_STATUS)
        self.message.set('Error: {}'.format(message))

    def finish(self):
        '''
        This will be called by the worker if the job script ran w/o error.
        '''

        self.status.set(self.DONE_STATUS)
        self.progress.set(100)
        warnings = self.warnings.get()

        if warnings:
            warnings = [
                w.replace("WARNING", "<font color={}>WARN</font>".format(color.WARNING_COLOR))
                for w in warnings
            ]
            self.message.set("Job Finished with %d warning(s):\n * %s"
                             % (len(warnings), "\n * ".join(warnings)))
        else:
            self.message.set('Job Finished without error.')

    def cancel(self, message=""):
        '''
        This will be called by the worker if the job has been cancelled
        '''
        self.status.set(self.CANCELLED_STATUS)
        if not message:
            message = 'Job has been cancelled by %r.' % self._should_stop.get()
        self.message.set(message)

    def final(self):
        """
        This will be called at the very end whatever the job state (normal end, error, cancel, ...)
        """

        import getpass
        import json
        from smks_studio.flow.burrow.project.shot import Shot

        if isinstance(self._jobs, SingleRunningJobs):
            if self._jobs.running_job.get() == self:
                self._jobs.unlock()
        self.root().session().publish(message=json.dumps(dict(
            user=getpass.getuser(),
            namespace="kabaret.smks_studio.%s" % self.__class__.__name__,
            content="Job Ended\nprogress:100",
            origin_pid=self.origin_pid.get()
        )))

        message = self.message.get().split('\nInternal', 1)
        message[0] = "<b>{}</b>".format(message[0])
        message = ('\nInternal'.join(message)).replace('\n', '<br/>')
        date = datetime.datetime.fromtimestamp(self.timestamp.get()).strftime('%Hh%M')

        if self.status.get() == self.ERROR_STATUS:
            status_type = "error"
            status_label = "<b><font color={}>ERROR</font></b>".format(color.ERROR_COLOR)
        elif self.status.get() == self.CANCELLED_STATUS:
            status_type = "warning"
            status_label = "<b><font color={}>CANCELLED</font></b>".format(color.WARNING_COLOR)
        elif self.warnings.get():
            status_type = "warning"
            status_label = "<b><font color={}>DONE</font></b>".format(color.WARNING_COLOR)
        elif not self.notify_end.get():
            self._parent.touch()
            return
        elif self.status.get() == self.DONE_STATUS:
            status_type = 'info'
            status_label = '<b><font color="#5F8">DONE</font></b>'
            message = status_label
        else:
            status_type = 'info'
            status_label = '<b>%s</b>' % self.status.get()

        task = self._parent.get_task()

        entity = task.get_entity()
        section_title_label = (
            "<h3>"
            "<font color={}>{}</font>"
            "<font color={}> {}</font>"
            "<font color={}> {}</font>"
            "</h3>"
        ).format(
            color.VALID_COLOR,
            entity.get_entity().name() if type(entity) is Shot else "",
            color.INFO_COLOR,
            entity.name(),
            color.WARNING_COLOR,
            task.name()
        )
        job_title_label = self.title().replace(" Job", "").replace("Make ", "")

        self.root().session().publish(job=json.dumps(dict(
            user=getpass.getuser(),
            type=status_type,
            namespace="kabaret.smks_studio.%s" % self.__class__.__name__,
            section=section_title_label,
            title=job_title_label,
            status=status_label,
            message=message,
            date=date,
            details="See {} for more information".format(self.get_log_filename()),
            origin_pid=self.origin_pid.get()
        )))
        self._parent.touch()

    def stop(self):
        import getpass
        import time

        self._should_stop.set(getpass.getuser())
        i = 0
        while self.status.get() not in (self.DONE_STATUS, self.ERROR_STATUS, self.CANCELLED_STATUS) and i < 5:
            time.sleep(1)
            i = i + 1
        if i >= 5:
            self.cancel()
            self.kill()
            if isinstance(self._jobs, SingleRunningJobs):
                if self._jobs.running_job.get() == self:
                    self._jobs.unlock()

    def _create_process(self, command_args):
        import time

        logger = logging.getLogger("kabaret.smks_studio.%s" % self.__class__.__name__)
        self.origin_pid.set(os.getpid())

        shell = False
        if self.show_console.get():
            command_args = ['start', '/W', '/min', 'cmd',
                            '/C'] + command_args  # use /K instead of /C to keep shell open ?
            shell = True

        env_dict = self.get_environment_dict()

        logger.debug('### LocalJob Command Line ###\n' + subprocess.list2cmdline(command_args))
        logger.info("Running local job {}...\nprogress:0".format(os.path.basename(command_args[0])))

        process_kwargs = self.default_subprocess_options()
        process_kwargs.update(dict(
            shell=shell, env=env_dict
        ))

        self._process = subprocess.Popen(command_args, **process_kwargs)
        time.sleep(1.5)

        if self._process.poll() is not None:
            logger.info("Process %s ended\nprogress:100" % command_args[0])
            if self._process.returncode < 0 or self.status.get() == self.WAIT_STATUS:
                logger.error("Process {} failed".format(command_args[0]))

        return self

    def kill(self):
        if self._process:
            if self._process.poll() is None:
                self._process.kill()
        else:
            self.stop()

    def wait(self, timeout=-1, raise_error=False):
        import time
        time.sleep(0.2)
        elapsed = 0
        if self._process:
            while self._process.poll() is None:
                time.sleep(1)
                elapsed = elapsed + 1
                if elapsed > timeout > 0:
                    break

        while self.status.get() not in (PythonLocalJob.DONE_STATUS, PythonLocalJob.ERROR_STATUS,
                                        PythonLocalJob.CANCELLED_STATUS):
            time.sleep(1)
            elapsed = elapsed + 1
            if elapsed > timeout > 0:
                return
        if raise_error and self.status.get() in (PythonLocalJob.ERROR_STATUS, PythonLocalJob.CANCELLED_STATUS):
            raise RuntimeError("Job ends with error: %s" % self.message.get())

    def summary(self):
        status = self.status.get()
        if status == self.ERROR_STATUS:
            status = "<font color='#F05656'>%s</font>" % status
        return "%s: <b>Progression</b>=%d%% <b>Status</b>=%s" % \
               (self._jobs.name(), self.progress.get(), status)

    def get_log(self):
        try:
            with open(self.log_filename.get()) as fp:
                return fp.read()
        except Exception as e:
            print(e)
            return ""

    def submit(self):
        '''
        Must be implemented to execute the job in another process.
        '''
        raise NotImplementedError()
        # example:

    #        cmd = ('start', 'cmd', '/C', executable, self.oid()) # use /K instead of /C to keep shell open
    #        env = os.environ.copy()
    #        subprocess.Popen(cmd, shell=True, env=env)

    def process_warning(self, low_line, line):
        if low_line.startswith('error:'):
            low_line = low_line[7:]
        line = line.split('kabaret.smks_studio', 1)[-1]
        warning_type = 'Unclassified'
        if 'texture' in low_line or 'does not exist' in low_line:
            warning_type = 'Path'
        if 'multiple shapes' in low_line:
            warning_type = 'Dirty Shapes'
        if 'homonyms ' in low_line:
            warning_type = 'Homonyms'
        elif 'match' in low_line:
            warning_type = 'Match'
            if 'object' in low_line:
                warning_type = 'Object Match'
            if 'attribute' in low_line:
                warning_type = 'Attribute Match'
            if ' id ' in low_line:
                warning_type = 'ID Match'
        elif 'bksn' in low_line:
            warning_type = 'BKSN'
        if 'blender' in low_line:
            warning_type = 'Blender %s' % warning_type
            line = line.replace('(Blender)', '')
        elif 'maya' in low_line:
            warning_type = 'Maya %s' % warning_type
            line = line.replace('(Maya)', '')
        return warning_type, line

    def write_formatted_log(self, report_filename):
        assets = dict()
        title = self.title()
        current_asset = title
        assets[current_asset] = dict(warnings=dict(), errors=dict())
        filename = self.log_filename.get()

        current_warning = None

        with open(filename) as log_fp:
            for line in log_fp.readlines():
                if current_warning:
                    if line.startswith('\t'):
                        current_warning[2].append(line)
                        continue
                    else:
                        warning_type, warning, sublines = current_warning
                        warning += '<ul>%s</ul>' % ''.join('<li>%s</li>' % sl.replace('\t-', '') for sl in sublines)
                        assets[current_asset]['warnings'][warning_type].append(warning)
                        current_warning = None
                if 'Batch ENDED' in line:
                    break

                if 'Execute script for' in line:
                    current_asset = line.rsplit('Execute script for', 1)[-1]
                    if current_asset not in assets:
                        assets[current_asset] = dict(warnings=dict(), errors=dict())
                if current_asset:
                    low_line = line.lower()
                    if "Job Finished " in line:
                        continue
                    if ' warning' in low_line or ' error' in low_line or ' ERR:' in line or "WARN" in line:
                        warning_type, line = self.process_warning(low_line, line)
                        if warning_type not in assets[current_asset]['warnings']:
                            assets[current_asset]['warnings'][warning_type] = []
                        if line.endswith(':\n'):
                            current_warning = (warning_type, line, [])
                            continue
                        assets[current_asset]['warnings'][warning_type].append(line)

        with open(report_filename, mode='w') as report:
            report.write("<style>%s</style>" % self.REPORT_STYLE)
            for asset, info in assets.items():
                if asset == title:
                    report.write('<h2>%s</h2>' % asset)
                else:
                    report.write('<h1>%s</h1>' % asset)
                report.write('<div class="asset">')
                warnings_dict = info['warnings']
                if warnings_dict:
                    for type, warnings in warnings_dict.items():
                        report.write('<h3 class="%s">%s</h3>' % (type.lower(), type))
                        report.write('<ul class="warnings">')
                        for warning in warnings:
                            report.write('<li>%s</li>' % warning)
                        report.write('</ul>')
                elif asset != title or len(assets) == 1:
                    report.write('<h4 class="valid">Everything is ok</h4>')
                report.write('</div>')


class ShowWarning(LocalJobLogEditAction):
    _job = flow.Parent()

    def allow_context(self, context):
        filename = self._job.log_filename.get()
        return filename and os.path.isfile(filename)

    def _get_command_args(self, button):
        '''
        Subclasses may return None here to cancel the command.
        '''
        import tempfile

        filename = self._get_edited_path(button)
        executable = self._get_executable(button)

        tmp_file = tempfile.NamedTemporaryFile(suffix='.log', delete=False)
        warnings = []
        with open(filename) as log_fp:
            for line in log_fp.readlines():
                if 'warning' in line.lower() or 'error' in line.lower():
                    warnings.append(line.encode('utf-8'))
        tmp_file.writelines(warnings)
        return [executable, tmp_file.name]


class ShowFormattedLog(SmksAction):
    _job = flow.Parent()

    def allow_context(self, context):
        filename = self._job.log_filename.get()
        return filename and os.path.isfile(filename)

    def run(self, button):
        '''
        Subclasses may return None here to cancel the command.
        '''
        import tempfile

        tmp_file = tempfile.NamedTemporaryFile(suffix='.html', encoding='utf-8', mode='w', delete=False)
        tmp_file.close()
        self._job.write_formatted_log(tmp_file.name)
        os.startfile(tmp_file.name)


class PythonLocalJob(LocalJob):

    def submit(self):
        import os
        import sys
        import smks_studio
        import smks_studio.flow.common.jobs.worker.python_worker as python_worker

        python = sys.executable
        if "python" not in python:
            python = os.path.join(os.getenv("PYTHONDIR", r"R:\third_party\Python3KBR"), "python")

        command_args = [python, '-m', python_worker.__name__, self.oid()]
        env_dict = os.environ.copy()
        for key in list(env_dict):
            if 'python' in key.lower():
                del env_dict[key]

        env_dict['PYTHONPATH'] = ';'.join((
            os.path.dirname(os.path.dirname(smks_studio.__file__)),
            os.path.dirname(python_worker.__file__)
        ))

        shell = False
        if self.show_console.get():
            command_args = ['start', '/min', 'cmd', '/C'] + command_args  # use /K instead of /C to keep shell open ?
            shell = True

        logging.getLogger('kabaret.smks_studio.maya').debug('### LocalJob Command Line ###\n' +
                                                            subprocess.list2cmdline(command_args))
        env_dict = dict([(str(key), str(value)) for key, value in env_dict.items()])

        self._process = subprocess.Popen(command_args, shell=shell, env=env_dict, stdout=sys.stdout)
        return self._process


class MayaLocalJob(LocalJob):
    _task = flow.Parent(3)

    def get_environment_namespace(self):
        try:
            return "Maya", self._task.get_environment_namespace()
        except Exception as e:
            logging.getLogger("kabaret.smks_studio.job").debug(str(e))
            return "Maya"

    def submit(self):
        import smks_studio.flow.common.jobs.worker.maya_worker as maya_worker

        env = self.root().project().get_environment(self.get_environment_namespace())
        if isinstance(env, list):
            env = env[0]
        command_args = [env.get_mayapy(), '-m', maya_worker.__name__, self.oid()]
        return self._create_process(command_args)


class NukeLocalJob(LocalJob):

    def get_environment_namespace(self):
        return "Nuke"

    def get_nuke_exe(self):
        from ..action.nuke import NukeEdit
        return NukeEdit.get_default_executable('')

    def get_environment_dict(self):
        env_dict = super(NukeLocalJob, self).get_environment_dict()
        if "NUKE_PATH" in env_dict:
            del env_dict["NUKE_PATH"]  # do not load plugins, too slow
        return env_dict

    def submit(self):
        import os
        import smks_studio.flow.common.jobs.worker.nuke_worker as worker

        env = self.root().project().get_environment(self.get_environment_namespace())

        if isinstance(env, list):
            env = env[0]

        command_args = [env.get_editor(), '-V', '2', '-t',
                        os.path.abspath(worker.__file__).replace('\\', '/').replace('.pyc', '.py'), self.oid()]

        return self._create_process(command_args)


class HoudiniLocalJob(LocalJob):
    """
    Houdini Job
    """

    _parent = flow.Parent(3)
    _task = flow.Parent(2)

    def get_environment_namespace(self):
        try:
            return "Houdini", self._task.get_environment_namespace()
        except:
            return "Houdini"

    def submit(self):
        import smks_studio.flow.common.jobs.worker.houdini_worker as worker
        env = self.root().project().get_environment(self.get_environment_namespace())

        if isinstance(env, list):
            env = env[0]

        command_args = [env.get_hython(), "-m", worker.__name__, self.oid()]
        return self._create_process(command_args)


class ClearJobsAction(flow.Action):
    _CONFIRM_MSG = 'Confirm? (NO UNDO!)'

    _jobs = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(ClearJobsAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return [self._CONFIRM_MSG]

    def run(self, button):
        if button != self._CONFIRM_MSG:
            return
        self.message.set('Clearing job history...')
        self._jobs.clear()
        self.message.set('Job history cleared.')


class UpdateStatsAction(flow.Action):
    _jobs = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(UpdateStatsAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def run(self, button):
        if button == 'Confirm':
            self._jobs._update_stats(self.message)


class Jobs(SmksMap):
    ICON = 'job'

    _task_job = flow.Parent()

    clear_history = flow.Child(ClearJobsAction)
    update_stats = flow.Child(UpdateStatsAction)

    @classmethod
    def mapped_type(cls):
        '''
        Must be implemented by subclasses to return the job type (a
        subclass of smks_studio.flow.common.jobs.local_job.LocalJob)
        '''
        raise NotImplementedError()

    def create_job(self, show_console=False, force=False, job_type=None):
        """
        :param bool show_console:
        :param bool force:
        :param type job_type: the type of the new job, should be a class inheriting from LocalJob
        :rtype: smks_studio.flow.common.jobs.local_job.LocalJob
        """
        import time
        import datetime
        import getpass

        timestamp = time.time()
        time_str = datetime.datetime.now().strftime('%Y_%m_%d_%Hh%M_%S_%f')
        user = getpass.getuser()
        job_name = '%s_%s_%s' % (self._task_job.name(), time_str, user)

        job = self.add(job_name, object_type=job_type)
        job.user.set(user)
        job.timestamp.set(timestamp)
        job.show_console.set(show_console)
        return job

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Message']

    def rows(self):
        rows = []
        for name in reversed(self.mapped_names()):
            job = self.get_mapped(name)
            row_id = job.oid()
            infos, user = job.name().rsplit('_', 1)
            name, y, m, d, hm, s, ms = infos.rsplit('_', 6)  # we need to cut from the end!
            date = '%s-%s-%s %s.%s' % (y, m, d, hm, s)
            row_data = dict(
                Date=date,
                User=user,
                Status=job.status.get(),
                Progress='%i%%' % (job.progress.get(),),
                Message=job.message.get().replace('\n', ' | ')
            )
            rows.append((row_id, row_data))
        return rows

    def _update_stats(self, message):
        message.set('No Statistic for this job collection :/')

    def last_job(self):
        job_names = self.mapped_names()
        if not job_names:
            return None
        return self.get_mapped(job_names[-1])


class RunJobAction(SmksAction):
    """
    Submit an external watched job
    """

    ICON = 'job'
    OK = 'Submit'

    _parent = flow.Parent()

    show_console = flow.BoolParam(False).ui(editor='bool', hidden=True)
    force = flow.BoolParam(False).ui(editor="bool", hidden=True)

    def __init__(self, parent, name):
        super(RunJobAction, self).__init__(parent, name)
        self._confirmed = False

    def action_brief(self):
        return "Submit and run a new %r instance" % self._get_jobs('').mapped_type().__name__

    def _configure_job(self, job, button):
        '''
        Must be implemented by subclasses to set the values of
        the job parameters before its script is built
        '''
        raise NotImplementedError()

        # example:
        job.bake.set(self.bake.get())
        job.cook.set(self.cook.get())
        job.export_cam.set(self.export_cam.get())

    def _get_jobs(self, button):
        return self._parent.jobs

    def get_buttons(self):
        self._confirmed = False
        self.message.set('Job submission')
        return super(RunJobAction, self).get_buttons()

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return

        jobs = self._get_jobs(button)
        if isinstance(jobs, SingleRunningJobs):
            if jobs.locked() and not jobs.ALLOW_MULTIPLE_RUNNING:
                if self.force.get():
                    self._get_jobs(button).unlock(1)
                else:
                    if not self._confirmed:
                        self._confirmed = True
                        self.message.set("<font color='orange'><b>WARNING:</b> a job is already running</font>"
                                         "<br/> if you know what you are doing, confirm submission:")
                        return self.get_result(close=False)
                    else:
                        self._get_jobs(button).unlock(6)
        job = self._get_jobs(button).create_job(show_console=self.show_console.get())
        self._configure_job(job, button)
        job.submit()
        self._get_jobs(button).touch()

    def run_without_confirm(self, show_console=None):
        if show_console is None:
            show_console = bool(self.show_console.get())

        button = self.OK
        jobs = self._get_jobs(button)
        if isinstance(jobs, SingleRunningJobs):
            if jobs.locked():
                jobs.unlock(6)

        job = self._get_jobs(button).create_job(show_console=show_console)
        self._configure_job(job, button)
        job.submit()
        self._get_jobs(button).touch()


class StopCurrentJobAction(flow.Action):
    _jobs = flow.Parent()

    CANCEL, OK = 'Cancel', 'Stop It Now !'

    def allow_context(self, context):
        return self._jobs.locked()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to ask the current job to stop<br/>\nWould you continue ?")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._jobs.unlock(5)


class SingleRunningJobs(Jobs):
    """
    Jobs which forbids many jobs to run at the same time
    """

    ALLOW_MULTIPLE_RUNNING = False

    running_job = flow.relations.Connection(LocalJob).ui(editable=False)
    stop_current_job = flow.Child(StopCurrentJobAction)

    def create_job(self, show_console=False, force=False, job_type=None):
        """
        :param bool show_console:
        :param bool force:
        :param type job_type: the type of the new job, should be a class inheriting from LocalJob
        :rtype: smks_studio.flow.common.jobs.local_job.LocalJob
        """
        if self.locked():
            if force:
                self.unlock(5)
                time.sleep(1)
            else:
                raise RuntimeError(
                    "Cannot run a new Job when another is currently running (running_job={})".format(
                        self.running_job.get().pid.get())
                )
        job = super(SingleRunningJobs, self).create_job(show_console, force)
        return job

    def unlock(self, wait=-1):
        import signal
        import socket

        current_job = self.running_job.get()
        if self.locked():
            i = 0
            current_job.stop()
            while not current_job.is_ended():
                time.sleep(1)
                if wait > 0:
                    i = i + 1
                    if i > wait:
                        break
            time.sleep(1.0)
            if current_job.pid.get() != 0 and current_job.host.get() == socket.gethostbyname(socket.gethostname()):
                try:
                    os.kill(current_job.pid.get(), signal.SIGTERM)  # or signal.SIGKILL
                except OSError:
                    pass
                else:
                    if not current_job.is_ended():
                        current_job.cancel()
                    logger = logging.getLogger("kabaret.smks_studio.%s" % self.__class__.__name__)
                    logger.info("The job %s (PID: %s) has been killed" %
                                (current_job.name(), current_job.pid.get()))

        self.running_job.set(None)

    def wait_current_job(self, timeout=-1, raise_error=False):
        current_job = self.last_job()
        if current_job:
            current_job.wait(timeout=timeout, raise_error=raise_error)

    def lock(self, job):
        if job != self.running_job.get():
            if not self.ALLOW_MULTIPLE_RUNNING:
                self.unlock(5)
            self.running_job.set(job)

    def locked(self):
        """
        :return: True if a job is already running
        :rtype: bool
        """
        if self.ALLOW_MULTIPLE_RUNNING:
            return False
        current_job = self.running_job.get()
        if current_job:
            return current_job.status.get() not in (PythonLocalJob.DONE_STATUS, PythonLocalJob.ERROR_STATUS,
                                                    PythonLocalJob.CANCELLED_STATUS)
        return False

    def summary(self):
        if self.locked():
            return self.running_job.get().summary()
        elif len(self):
            last = self.mapped_items()[-1]
            if last.status.get() == LocalJob.ERROR_STATUS:
                return last.summary()
        return ''

    def clear(self):
        self.running_job.set(None)
        super(Jobs, self).clear()


class GoToLastJobAction(SmksAction):
    ICON = 'job'

    def jobs_list(self):
        """return all Jobs of the task"""
        raise NotImplementedError()

    def allow_context(self, context):
        return any(len(jobs.mapped_names()) > 0 for jobs in self.jobs_list())

    def needs_dialog(self):
        return False

    def action_brief(self):
        return "Go to the last job page"

    def run(self, button):
        last_job = None
        for jobs in self.jobs_list():
            try:
                job = jobs.get_mapped(jobs.mapped_names()[-1])
            except IndexError:
                continue
            else:
                if last_job is None or job.timestamp.get() > last_job.timestamp.get():
                    last_job = job
        if not last_job:
            raise RuntimeError("No Job found")
        return self.get_result(goto=last_job.oid())
