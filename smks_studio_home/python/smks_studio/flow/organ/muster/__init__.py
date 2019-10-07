"""
This module contains utils for Muster management
"""

# lib imports
import sys
import os
import subprocess
import getpass
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ..utils.python import get_call_script, get_function_script

from ..organ_procs import utils

from ..event_log import EventLog


def clean_path(path):
    return os.path.abspath(os.path.normpath(path).replace('\\', '/'))


class TestConnectAction(flow.Action):
    _muster = flow.Parent(2)

    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()

    def get_buttons(self):
        self.message.set('')
        return ['Test']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Test':
            self.message.set('What button is that?!?')
            return
        ok, message = self._muster.check_connection()
        if ok:
            message = "<font color='green'>%s</font>" % message
        else:
            message = "<font color='red'>%s</font>" % message
        self.message.set(message)
        return self.get_result(close=False)


class OverridPasswordAction(flow.Action):
    _v = flow.Parent()

    new_password = flow.Param('').ui(editor="password")

    def get_buttons(self):
        self.message.set('Enter the password you want to use.')
        return ['Use Password']

    def needs_dialog(self):
        return True

    def run(self, button):
        password = self.new_password.get().strip()
        self._v.set_use_overridden(password)
        self.new_password.set('')


class UseDefaultPasswordAction(flow.Action):
    _v = flow.Parent()

    def get_buttons(self):
        self.message.set('Remove any overridden password ?')
        return ['Confirm ?']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Confirm ?':
            return
        self._v.set_use_default()


class PasswordInfoValue(flow.values.Value):
    use_default = flow.Child(UseDefaultPasswordAction)
    override_password = flow.Child(OverridPasswordAction)

    def get_password_file_path(self):
        return os.path.join(os.environ['USERPROFILE'], 'smks_muster_auth')

    def set_use_default(self):
        password_file_path = self.get_password_file_path()
        if os.path.exists(password_file_path):
            os.unlink(password_file_path)
        self.update_value()

    def set_use_overridden(self, password):
        with open(self.get_password_file_path(), 'w') as fh:
            fh.write(password)
        self.update_value()

    def update_value(self):
        password_file_path = self.get_password_file_path()
        if os.path.exists(password_file_path):
            self.set('Using Overridden Password')
        else:
            self.set('Using Default Password')

    def get_password(self):
        path = self.get_password_file_path()
        if os.path.exists(path):
            with open(self.get_password_file_path(), 'r') as fh:
                p = fh.read().strip()
        else:
            p = 'supamonk09,'
        return p


class MusterConfig(flow.Object):
    password_mode = flow.Param('Using Default', PasswordInfoValue).ui(editable=False)
    server_address = flow.Param('supafarm01').ui(editable=False)
    server_port = flow.Param(9881).ui(editable=False)
    install_path = flow.Computed()
    sdk_path = flow.Computed()

    test_connection = flow.Child(TestConnectAction)

    def get_console_exe(self):
        return os.path.join(self.install_path.get(), 'Console.exe')

    def compute_child_value(self, child_value):

        if child_value is self.install_path:
            self.install_path.set(r'I:\bin\MUSTER9\Muster9.0.12')
        elif child_value is self.sdk_path:
            if sys.version_info[0] < 3:
                python_folder = "python27"
            else:
                python_folder = "python33"
            self.sdk_path.set(os.path.join(r"I:\bin\MUSTER9\Muster9.0.12\sdk\libs\win64", python_folder))
        else:
            super(MusterConfig, self).compute_child_value(child_value)

    def get_user_and_password(self):
        return str(getpass.getuser()), str(self.password_mode.get_password())


class Log(EventLog):

    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()


class OpenMusterConsoleAction(flow.Action):
    ICON = 'muster8'

    _muster = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(OpenMusterConsoleAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def allow_context(self, context):
        return True

    def run(self, button):
        config = self._muster.config
        username, password = config.get_user_and_password()
        cmd = [config.get_console_exe()]
        cmd += ['-connect']
        cmd += ['-server', config.server_address.get()]
        cmd += ['-user', username, '-pass', password]
        subprocess.Popen(cmd)


class Muster(flow.Object):
    # From the doc https://www.vvertex.com/wiki/doku.php?id=muster:8.0:classes_reference
    MERR_STATUS_DISCONNECTED = 0
    MERR_STATUS_UNAUTHENTICATED = 1
    MERR_STATUS_OK = 2
    MERR_STATUS_CONNECTED = 3
    MERR_STATUS_FAILED = 4

    MERR_ERR_OK = 0
    MERR_ERR_INSUFFICIENT_USER_RIGHTS = 1
    MERR_ERR_FAILED = 2
    MERR_ERR_AUTHENTICATION_FAILED = 3

    open_console = flow.Child(OpenMusterConsoleAction)
    config = flow.Child(MusterConfig)
    log = flow.Child(Log)

    def __init__(self, *args, **kwargs):
        super(Muster, self).__init__(*args, **kwargs)

    def _log(self, event_name, details):
        self.log.add_entry(event_name, details)

    def fetch_pools(self):
        self._log('Fetching Pools', 'not yet implemented, returning static list')
        return ['SUPA_ALL', 'SUPAFARM', 'NUKE']

    def log_error(self, context_description, err_description):
        self._log('Error', context_description + ': ' + err_description)

    def submit_error(self, scene_oid, err_description):
        self._log('Error', 'Could not submit job for %s: %s' % (scene_oid, err_description))

    def check_connection(self):
        from smks_studio.flow.organ.muster.worker import check_connection
        return self.run_mpython(check_connection.__file__.replace('.pyc', '.py'))

    def get_session_params(self):
        username, password = self.config.get_user_and_password()
        return {
            'host': str(self.config.server_address.get()),
            'port': int(self.config.server_port.get()),
            'username': str(username),
            'password': str(password)
        }

    def get_vray_job_name(self, project_name, scene_path, version, cam_name, render_name):
        scene_name = os.path.basename(scene_path).split('=')[-1]
        return '%s %s (%s) %s' % (
            project_name,
            scene_name,
            version,
            render_name
        )

    def job_folder_path(self, dept, file_object):
        project_name = str(self.root().project().name())
        film_seq_shot = file_object.path_basename().split('-', 1)[0]
        return [project_name] + film_seq_shot.split('_') + [dept]

    def dict_to_env_str(self, env):
        IS_MUSTER9 = True  # getpass.getuser() in ('zwib', 'dee')
        if not IS_MUSTER9:
            # MUSTER8:
            env_str = ','.join(['%s=%s' % (k, v) for k, v in sorted(env.items())])
        else:
            # MUSTER9:
            def nice(v):
                r = v
                for c in '\\;=':
                    r = r.replace(c, '\\' + c)
                return r  # .replace('/', '\\')

            env_str = ';'.join(['%s=%s' % (k, nice(v)) for k, v in sorted(env.items())])
        return env_str

    @classmethod
    def process_killer(cls, process, delay=35):
        import time
        import logging

        process_time = 0
        sleep_time = 7
        end = int(delay/sleep_time)
        for i in range(1, end):
            time.sleep(sleep_time)
            process_time = process_time + sleep_time
            logging.getLogger('kabaret.smks_studio.muster').debug("Process is running since %ds" % process_time)

        if process and process.poll() is None:
            logging.getLogger('kabaret.smks_studio.muster').error("Process %r too long, killing it" % process)
            process.terminate()
            time.sleep(2)
            try:
                process.kill()
            except OSError:
                pass

    @classmethod
    def watch_process(cls, process):
        import time
        import threading

        threading.Thread(target=cls.process_killer, args=[process, 120]).start()
        errors = []
        out = []

        try:
            while process and process.returncode is None:
                time.sleep(1)
                line = process.stdout.readline()
                while line:
                    if 'FATAL' in line.upper():
                        raise RuntimeError(line)
                    sys.stdout.write(line)
                    out.append(line)
                    line = process.stdout.readline()
                line = process.stderr.readline()
                while line:
                    if 'FATAL' in line.upper():
                        raise RuntimeError(line)
                    errors.append(line)
                    line = process.stderr.readline()
                process.poll()
                sys.stdout.flush()
        except (OSError, IOError, RuntimeError) as e:
            errors.append(repr(e))
        if errors and process.returncode != 0:
            raise RuntimeError("Error when executing Muster:\n%s\n\n%s" % ('\n'.join(out), '\n'.join(errors)))
        return '\n'.join(out)

    def run_mpython(self, script_path, *args, **kwargs):
        import json
        from smks_studio.flow.organ.muster.worker import muster_worker

        muster_env = dict((key, value) for key, value in os.environ.items()
                          if 'python' not in key.lower() or 'python' not in value.lower())
        muster_env = dict((key, value) for key, value in muster_env.items()
                          if 'muster' not in key.lower() or 'muster' not in value.lower())
        muster_env['PYTHONPATH'] = os.path.dirname(muster_worker.__file__)
        muster_env = dict([(str(key), str(value)) for key, value in muster_env.items()])
        install_path = str(self.config.install_path.get())
        muster_env['MUSTER'] = install_path
        muster_env['MUSTER9'] = install_path

        session_param = self.get_session_params()

        args = [
            os.path.join(self.config.install_path.get(), "MPython"),
            '-m', 'muster_worker',
            '-H', session_param['host'],
            '--port', str(session_param['port']),
            '-u', session_param['username'],
            '--password', session_param['password'],
            '--args', '"%s"' % json.dumps(args).replace('"', muster_worker.double_quote_token),
            '--kwargs', '"%s"' % json.dumps(kwargs).replace('"', muster_worker.double_quote_token),
            '%s' % script_path,
        ]
        process = subprocess.Popen(args, env=muster_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = self.watch_process(process)
        try:
            return json.loads(out.split('\n')[-1])
        except:
            pass

    def submit_vray_job(
            self,
            template_id, dept, project_tools_path,
            scene_object, vrak_object, output_path, version, maya_project_path,
            render_eids, cam_names, vrak_render_layer,
            first, last, step, image_extension, image_width, image_height, environment,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True
    ):
        import json
        from . import maya_render_vrak_hooker
        from .worker import submit_job

        from smks_studio.flow.organ.organ_procs import utils
        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        output_path = str(output_path)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        render_eids = [str(i) for i in render_eids]
        cam_names = [str(i) for i in cam_names]
        image_extension = str(image_extension)

        scene_oid = str(scene_object.oid())
        self._log('Creating', 'Vray Jobs for ' + scene_oid)

        project_name = str(self.root().project().name())

        # Set the version on the files we render:
        scene_path = str(scene_object.filename.get())
        scene_path = utils.set_version_on_version(scene_path, to_set=version, on_version='VALID', messager=messager)
        notes = utils.get_version_message(scene_path, version='VALID', messager=messager)
        if notes:
            # The \n char is not allowed in string fields :/
            notes = notes.replace('\n', ' | ')

        vrak_path = str(vrak_object.filename.get())
        vrak_path = utils.set_version_on_version(vrak_path, to_set=version, on_version='VALID', messager=messager)

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0]
        job_folder_path = self.job_folder_path(dept, scene_object)

        jobs = []
        for cam_name in cam_names:
            for render_eid in render_eids:
                target = dict()
                render_name = render_eid.rsplit('/', 1)[-1]
                img_basename = scene_basename + '-Render_' + render_name
                output_folder = os.path.join(output_path, img_basename)
                destination_folder = utils.ensure_folder_version_exists(output_folder, version, messager)
                pre_render_cmd = maya_render_vrak_hooker.get_muster_pre_render_cmd(
                    vrak_path, render_eid, project_name, project_tools_path,
                )
                target['job_name'] = self.get_vray_job_name(project_name, scene_path, version, cam_name, render_name)
                target['job_file'] = scene_path
                target['job_output_folder'] = utils.get_in_repo(destination_folder, messager)
                target['extra'] = '-rl %s -im %s -of "%s" -x %s -y %s -cam %s -preRender %s' % (
                    vrak_render_layer,
                    os.path.join(target['job_output_folder'], img_basename).replace('\\', '/'),
                    image_extension,
                    image_width,
                    image_height,
                    cam_name,
                    pre_render_cmd,
                )
                jobs.append(target)
        specific_params = {
            'MAYADIGITS': ('int', 1),
            'KABARET_CLUSTER_ARGS':
                ('string', json.dumps(self.root().session().cmds.Cluster.get_connection_info())),
            'ENV_OID': ('string', environment.oid()),
        }

        jobs_id = self.run_mpython(
            submit_job.__file__.replace('.pyc', '.py'),
            template_id=template_id, project_name=project_name,
            env=environment.get_env(None, for_rendering=True), jobs=jobs,
            job_folder_path=job_folder_path, project_path=maya_project_path, frames=(first, last, step),
            priority=priority, packet_size=packet_size, pools=pools,
            dept=dept, paused=paused,
            specific_params=specific_params,
            notes=notes
        )
        self._log('Submited', '%i Vray Job(s) for %s' % (len(jobs_id), scene_oid))
        return jobs_id

    def submit_mental_ray_job(
            self,
            template_id, dept, project_tools_path,
            scene_object, output_path, version, maya_project_path,
            cam_names, render_layers, first, last, step, image_extension,
            image_width, image_height, environment,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True
    ):
        import json
        from . import maya_render_vrak_hooker

        from smks_studio.flow.organ.organ_procs import utils
        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        session = self.get_session()
        if session is None:
            self.submit_error(scene_object.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        output_path = str(output_path)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        cam_names = [str(i) for i in cam_names]
        image_extension = str(image_extension)

        scene_oid = str(scene_object.oid())
        self._log('Creating', 'Mental Ray Jobs for ' + scene_oid)

        project_name = str(self.root().project().name())

        # Set the version on the files we render:
        scene_path = str(scene_object.filename.get())
        scene_path = utils.set_version_on_version(scene_path, to_set=version, on_version='VALID', messager=messager)
        notes = utils.get_version_message(scene_path, version='VALID', messager=messager)
        if notes:
            # The \n char is not allowed in string fields :/
            notes = notes.replace('\n', ' | ')

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0]
        job_ids = []
        parent_id = self.ensure_folder_exists(session, scene_object, dept)

        for cam_name in cam_names:
            for render_layer in render_layers:
                img_basename = scene_basename + '-Render_' + render_layer
                output_folder = os.path.join(output_path, img_basename)
                destination_folder = utils.ensure_folder_version_exists(output_folder, version, messager)
                destination_folder = utils.get_in_repo(destination_folder, messager)

                job_name = self.get_vray_job_name(project_name, scene_path, version, cam_name, render_layer)
                logging.getLogger('kabaret.smks_studio.muster').debug(' -> ' + job_name)

                specific_params = {
                    'MAYADIGITS': ('int', 1),
                    'KABARET_CLUSTER_ARGS':
                        ('string', json.dumps(self.root().session().cmds.Cluster.get_connection_info())),
                    'ENV_OID': ('string', environment.oid()),
                }
                image_name = os.path.join(destination_folder, img_basename).replace('\\', '/')

                extra = '-rl %s -im %s -of "%s" -x %s -y %s -cam %s' % (
                    render_layer,
                    image_name,
                    image_extension,
                    image_width,
                    image_height,
                    cam_name,
                )
                def_script, call_script = get_call_script(
                    submit_job,
                    session_params=self.get_session_params(), template_id=template_id,
                    parent_id=parent_id, job_name=job_name, priority=priority,
                    packet_size=packet_size, pools=pools, project_name=project_name,
                    dept=dept, job_file=scene_path, job_project_path=maya_project_path, paused=paused,
                    specific_params=specific_params,
                    output_folder=destination_folder, frames=(first, last, step),
                    env=environment.get_env(None, for_rendering=True),
                    extra=extra,
                    notes=notes
                )
                script = def_script + '\n' + call_script

                self.run_mpython(script)
                self._log('Submited', '%i Mental Ray Job(s) for %s' % (len(job_ids), scene_oid))
        return job_ids

    def submit_nuke_job(
            self,
            dept, project_tools_path,
            script_object, output_path, version,
            render_node_names,
            first, last, step, image_extension,
            environment, width, height,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True, job_path=None
    ):
        import json

        if job_path is None:
            job_path = []

        messager = lambda x: sys.stderr.write('%s\n' % (x,))

        session = self.get_session()
        if session is None:
            self.submit_error(script_object.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        output_path = str(output_path)
        pools = str(pools)
        image_extension = str(image_extension)

        script_oid = str(script_object.oid())
        self._log('Creating', 'Nuke Job for ' + script_oid)

        project_name = str(self.root().project().name())

        # Set the version on the files we render:
        script_path = str(script_object.filename.get())
        script_path = utils.set_version_on_version(script_path, to_set=version, on_version='VALID', messager=messager)
        notes = utils.get_version_message(script_path, version='VALID', messager=messager)
        if notes:
            # The \n char is not allowed in string fields :/
            notes = notes.replace('\n', ' | ')

        script_basename = os.path.split(script_path)[-1].split('.', 1)[0]

        render_node_names = [str(n) for n in render_node_names]

        logging.getLogger('kabaret.smks_studio.muster').debug('-------------- Nuke Job --------')
        logging.getLogger('kabaret.smks_studio.muster').debug('dept        : %r' % dept)
        logging.getLogger('kabaret.smks_studio.muster').debug('script_path : %r' % script_path)
        logging.getLogger('kabaret.smks_studio.muster').debug('output_path : %r' % output_path)
        logging.getLogger('kabaret.smks_studio.muster').debug('version     : %r' % version)
        logging.getLogger('kabaret.smks_studio.muster').debug('render nodes: %r' % render_node_names)
        logging.getLogger('kabaret.smks_studio.muster').debug('range       : %r, %r, %r' % (first, last, step))
        logging.getLogger('kabaret.smks_studio.muster').debug('extension   : %r' % image_extension)
        logging.getLogger('kabaret.smks_studio.muster').debug('pools       : %r' % pools)
        logging.getLogger('kabaret.smks_studio.muster').debug('priority    : %r' % priority)
        logging.getLogger('kabaret.smks_studio.muster').debug('packet_size : %r' % packet_size)
        logging.getLogger('kabaret.smks_studio.muster').debug('paused      : %r' % paused)
        logging.getLogger('kabaret.smks_studio.muster').debug('--------------------------------')

        render_folder = ''

        job_ids = []
        parent_id = self.ensure_folder_exists(session, script_object, dept)

        specific_params = {
            'MAYADIGITS': ('int', 1),
            'KABARET_CLUSTER_ARGS':
                ('string', json.dumps(self.root().session().cmds.Cluster.get_connection_info())),
            'ENV_OID': ('string', environment.oid()),
        }

        for render_node_name in render_node_names:
            render_name = render_node_name
            img_basename = script_basename + '-Render_' + render_name
            output_folder = os.path.join(output_path, img_basename)
            output_folder = utils.ensure_folder_version_exists(output_folder, version, messager)
            output_folder = utils.get_in_repo(output_folder, messager)
            try:
                os.makedirs(output_folder)
            except OSError:
                pass
            job_name = '%s %s (%s) %s' % (
                project_name,
                script_basename,
                version,
                render_node_name
            )
            image_name = os.path.join(output_folder, img_basename) + '.%04d.' + image_extension

            this_env = environment.get_env(None, for_rendering=True)

            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_WIDTH'] = str(width)
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_HEIGHT'] = str(height)
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE'] = image_name.replace('=', '__MUSTERENV_EQUAL__')
            this_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_CONFIG_NAME'] = image_extension

            extra = '-X ' + render_node_name

            def_script, call_script = get_call_script(
                submit_job,
                session_params=self.get_session_params(), template_id=40,
                parent_id=parent_id, job_name=job_name, priority=priority,
                packet_size=packet_size, pools=pools, project_name=project_name,
                dept=dept, job_file=script_path, job_project_path='', paused=paused,
                output_folder=output_folder, frames=(first, last, step),
                specific_params=specific_params,
                env=this_env,
                extra=extra,
                notes=notes
            )
            script = def_script + '\n' + call_script
            self.run_mpython(script)

            self._log('Submited', '%i Vray Job(s) for %s' % (len(job_ids), script_path))
        return job_ids

    def submit_script_job(self, cmd, flags, dept, parent, env=None, pools='SUPA_ALL',
                          priority=1, packet_size=1, paused=True):
        # FIXME: many things here duplicate from flow.minus.jobs, it should be built from arguments
        if env is None:
            env = dict()

        session = self.get_session()
        if session is None:
            self.submit_error(parent.oid(), 'Could not connect to muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        pools = str(pools)

        job_oid = str(parent.oid())
        self._log('Creating', 'Kabaret MayaPy Job for ' + job_oid)

        project_name = str(self.root().project().name())

        logging.getLogger('kabaret.smks_studio.muster').debug('-------------- Kabaret MayaPy Job --------')
        logging.getLogger('kabaret.smks_studio.muster').debug('dept        : %r' % (dept,))
        logging.getLogger('kabaret.smks_studio.muster').debug('env         : %r keys' % (len(env),))
        logging.getLogger('kabaret.smks_studio.muster').debug('pools       : %r' % (pools,))
        logging.getLogger('kabaret.smks_studio.muster').debug('priority    : %r' % (priority,))
        logging.getLogger('kabaret.smks_studio.muster').debug('packet_size : %r' % (packet_size,))
        logging.getLogger('kabaret.smks_studio.muster').debug('paused      : %r' % (paused,))
        logging.getLogger('kabaret.smks_studio.muster').debug('--------------------------------')

        job_ids = []

        job_name = '%s %s' % (
            project_name,
            ' '.join(parent.oid().split('/')[3:-1])
        )

        specific_params = {'SCRIPTFLAGS': ('string', str(flags))}

        env_dict = env
        if 'COMPUTERNAME' in env_dict:
            del env_dict['COMPUTERNAME']
        for k, v in env_dict.items():
            if v.lower().startswith('e:'):
                del env_dict[k]

        def_script, call_script = get_call_script(
            submit_job,
            session_params=self.get_session_params(), template_id=42,
            parent_id=None, job_name=job_name, priority=priority,
            packet_size=packet_size, pools=pools, project_name=project_name, specific_params=specific_params,
            dept=dept, job_file=str(cmd.replace('/', '\\')), job_project_path='', paused=paused,
            output_folder='', frames=(0, 0, 0), env=env_dict,
        )
        script = def_script + '\n' + call_script
        self.run_mpython(script)

        self._log('Submited', '%i Vray Job(s) for %s' % (len(job_ids), str(cmd.replace('/', '\\'))))
        return job_ids
