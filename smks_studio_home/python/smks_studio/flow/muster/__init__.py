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

from smks_kabaret.flow import SmksObject

from smks_studio.flow.common.event_log import EventLog


EQ_TOKEN = '__MUSTERENV_EQUAL__'  # Muster interpret '=', so we replace it to keep an actual '='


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
            message = "<font color='#F05656'>%s</font>" % message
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
    server_address = flow.Param('supa-muster').ui(hidden=True)
    server_port = flow.Param(9881).ui(editable=False)
    install_path = flow.Computed()
    sdk_path = flow.Computed()

    test_connection = flow.Child(TestConnectAction)

    def get_console_exe(self):
        return os.path.join(self.install_path.get(), 'Console.exe')

    def compute_child_value(self, child_value):
        if os.path.isdir(r"C:\Program Files\Virtual Vertex\Muster 9"):
            install_path = r"C:\Program Files\Virtual Vertex\Muster 9"
        elif os.path.isdir(r"C:\software\muster\9.0.12"):
            install_path = r"C:\software\muster\9.0.12"
        else:
            install_path = r'I:\bin\MUSTER9\Muster9.0.12'
        if child_value is self.install_path:
            self.install_path.set(install_path)
        elif child_value is self.sdk_path:
            if sys.version_info[0] < 3:
                python_folder = "python27"
            else:
                python_folder = "python33"
            self.sdk_path.set(os.path.join(install_path, r"sdk\libs\win64", python_folder))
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
        self._process = None

    def muster_is_opened(self):
        if self._process:
            if self._process.returncode is not None:
                self._process = None
        return self._process is not None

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
        self._process = subprocess.Popen(cmd)


class Muster(SmksObject):

    class JOB_PATH_METHOD(object):
        TASK_BY_DEPARTMENT = 0
        DEPARTMENT_BY_TASK = 1

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/muster"
    ICON = 'muster'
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

    MAX_JOBS = 2

    open_console = flow.Child(OpenMusterConsoleAction)
    config = flow.Child(MusterConfig)  # type: MusterConfig
    log = flow.Child(Log)

    _pools = flow.Param(['SUPA_ALL', 'SUPAFARM', 'NUKE'])

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) <= UserType.get_level_of(UserType.LEAD_ARTIST)

    def _log(self, event_name, details):
        self.log.add_entry(event_name, details)
        
    def install_muster_api(self):
        import sys
        sys.path.append(self.config.sdk_path.get())
        os.environ["PATH"] += ";" + self.config.install_path.get()
        import MClientAPI
        err = MClientAPI.InitializeLibrary("")
        if err.getErrorCode() != 0:
            raise RuntimeError(err.getDescription())
        session = MClientAPI.InitializeSession()

        address = str(self.config.server_address.get())
        port = int(self.config.server_port.get())

        err = MClientAPI.Connect(session, address, port)
        if err.getErrorCode() != 0:
            raise RuntimeError(err.getDescription())

        username, password = "trobin", "supamonk09,"
        err = MClientAPI.Authenticate(session, username, password)
        if err.getErrorCode() != 0:
            raise RuntimeError(err.getDescription())
        return MClientAPI, session

    def fetch_pools(self, update=False):
        from smks_studio.flow.muster.worker import fetch_pools
        if update:
            pools = self.run_mpython(fetch_pools.__file__.replace('.pyc', '.py'))
            if pools:
                self._pools.set(pools)
        return self._pools.get()

    def log_error(self, context_description, err_description):
        self._log('Error', context_description + ': ' + err_description)

    def submit_error(self, scene_oid, err_description):
        self._log('Error', 'Could not submit job for %s: %s' % (scene_oid, err_description))

    def check_connection(self):
        from smks_studio.flow.muster.worker import check_connection
        return self.run_mpython(check_connection.__file__.replace('.pyc', '.py'))

    @classmethod
    def format_frames_value_from_range(cls, first, last, step=1):
        return "%s-%sx%s" % (first, last, step)

    @classmethod
    def format_frames_value_from_list(cls, frames):
        return ','.join([str(frame) for frame in frames])

    def get_session_params(self):
        username, password = self.config.get_user_and_password()
        return {
            'host': str(self.config.server_address.get()),
            'port': int(self.config.server_port.get()),
            'username': str(username),
            'password': str(password)
        }

    def get_job_name(self, project_name, scene_path, version, cam_name, render_name):
        scene_name = os.path.basename(scene_path).split('=')[-1]
        return '%s %s (%s) %s' % (
            project_name,
            scene_name,
            "Render " + version,
            render_name
        )

    def get_jobs_paths(self, ids):
        """
        returns the path of given jobs ids (/BurrowTest/Lighting/P001/loul.blend (V001) FX)
        :param ids: jobs ids
        """
        from smks_studio.flow.muster.worker import jobs_paths
        return self.run_mpython(jobs_paths.__file__.replace('.pyc', '.py'), ids)

    def job_folder_path(self, dept, file_object):
        project_name = str(self.root().project().name())
        film_seq_shot = file_object.path_basename().split('-', 1)[0]
        return [project_name] + film_seq_shot.split('_') + [dept]

    def job_folder_path_task_by_department(self, dept, asset_name):
        return [str(self.root().project().name()), dept, asset_name]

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
            return_code = process.poll()
            if return_code is not None:
                logging.getLogger('kabaret.smks_studio.muster').debug("Process terminate with code %r" % return_code)
                return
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

        threading.Thread(target=cls.process_killer, args=[process, 90]).start()
        errors = []
        out = []

        try:
            while process and process.returncode is None:
                time.sleep(1)
                line = process.stdout.readline()
                while line:
                    sys.stdout.write(line)
                    line = line.decode("latin1")
                    if 'FATAL' in str(line.upper()):
                        raise RuntimeError(line)

                    out.append(line)
                    line = process.stdout.readline()
                line = process.stderr.readline()
                while line:
                    line = line.decode("latin1")
                    if 'FATAL' in line.upper():
                        raise RuntimeError(line)
                    errors.append(line)
                    line = process.stderr.readline()
                process.poll()
                sys.stdout.flush()
        except (OSError, IOError, RuntimeError) as e:
            errors.append(repr(e))
        if errors:
            sys.stderr.writelines(errors)
            if not out or process.returncode != 0:
                raise RuntimeError("Error when executing Muster:\n%s\n\n%s\n" % ('\n'.join(out), '\n'.join(errors)))
        return '\n'.join(out)

    def run_mpython(self, script_path, *args, **kwargs):
        import json
        from smks_studio.flow.muster.worker import muster_worker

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
            '--args', '%s' % json.dumps(args).replace('"', muster_worker.double_quote_token),
            '--kwargs', '%s' % json.dumps(kwargs).replace('"', muster_worker.double_quote_token),
            '%s' % script_path,
        ]
        logging.getLogger("kabaret.smks_studio.muster").debug("Running Muster Python: %s" %
                                                              ' '.join(args))

        process = subprocess.Popen(args, env=muster_env,
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, shell=True)
        try:
            out = self.watch_process(process)
        except RuntimeError:
            raise
        try:
            return json.loads(out.split('\n')[-1])
        except ValueError as e:
            logging.error(str(e))
            raise

    def submit_vray_job(
            self,
            template_id, dept, project_tools_path,
            scene_object, vrak_object, render_folders, version, maya_project_path,
            render_eids, cam_names, vrak_render_layer,
            first, last, step, image_extension, image_width, image_height, environment,
            template_params, pools='SUPA_ALL', priority=1, packet_size=5, paused=True,
            inherit_previous_render=False
    ):
        from . import maya_render_vrak_hooker
        from .worker import submit_job

        logger = logging.getLogger('kabaret.smks_studio.muster')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        render_eids = [str(i) for i in render_eids]
        cam_names = [str(i) for i in cam_names]
        image_extension = str(image_extension)

        scene_oid = str(scene_object.oid())
        self._log('Creating', 'Vray Jobs for ' + scene_oid)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        messager("Getting scene\nprogress:10")
        scene_path = str(vs_system.get_direct_read_path(scene_object, revision_path=True, in_repo=True))
        vrak_path = str(vs_system.get_direct_read_path(vrak_object))

        vs_system.add_version_to_version(scene_object, version, vs_system.get_valid_version())
        vs_system.add_version_to_version(vrak_object, version, vs_system.get_valid_version())

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]
        job_folder_path = self.job_folder_path(dept, scene_object)

        jobs = []
        i = 0
        max = len(cam_names) * len(render_eids)
        for cam_name in cam_names:
            for render_eid in render_eids:
                messager("Configure Job for %r %r\nprogress:%r" % (cam_name, render_eid, 20 + i * 50.0 / max))
                target = dict()
                render_name = render_eid.rsplit('/', 1)[-1]
                img_basename = scene_basename + '-Render_' + render_name
                output_folder = render_folders.get_folder(img_basename, True)
                destination_folder = output_folder.ensure_version_exists(version, in_repo=True, inherit_previous_version=inherit_previous_render)
                pre_render_cmd = maya_render_vrak_hooker.get_muster_pre_render_cmd(
                    vrak_path, render_eid, project_name, project_tools_path,
                )
                target['job_name'] = self.get_job_name(project_name, scene_path, version, cam_name, render_name)
                target['job_file'] = scene_path
                target['job_output_folder'] = destination_folder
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
                i += 1
        specific_params = {
            'MAYADIGITS': ('int', 1)
        }
        specific_params.update(template_params)
        jobs_id = []
        i = 0

        while jobs[i:i+self.MAX_JOBS]:
            messager("Submitting jobs\nprogress:%r" % (70 + i * 30 / len(jobs)))
            jobs_id = jobs_id + self.run_mpython(
                submit_job.__file__.replace('.pyc', '.py'),
                template_id=template_id, project_name=project_name,
                env=environment.get_env(None, for_rendering=True), jobs=jobs[i:i+self.MAX_JOBS],
                job_folder_path=job_folder_path, project_path=maya_project_path, frames=(first, last, step),
                priority=priority, packet_size=packet_size, pools=pools,
                dept=dept, paused=paused,
                specific_params=specific_params,
                notes=''
            )
            i += self.MAX_JOBS
        self._log('Submited', '%i Vray Job(s) for %s' % (len(jobs_id), scene_oid))
        messager("Submited\nprogress:100")
        return jobs_id

    def submit_mental_ray_job(
            self,
            template_id, dept, project_tools_path,
            scene_object, render_folders, version, maya_project_path,
            cam_names, render_layers, first, last, step, image_extension,
            image_width, image_height, environment, template_params,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True,
            inherit_previous_render=False
    ):
        from . import maya_render_vrak_hooker
        from .worker import submit_job

        logger = logging.getLogger('kabaret.smks_studio.muster')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        cam_names = [str(i) for i in cam_names]
        image_extension = str(image_extension)

        scene_oid = str(scene_object.oid())
        self._log('Creating', 'Mental Ray Jobs for ' + scene_oid)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        scene_path = str(vs_system.get_direct_read_path(scene_object))

        vs_system.add_version_to_version(scene_object, version, vs_system.get_valid_version())

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]
        job_folder_path = self.job_folder_path(dept, scene_object)

        jobs = []
        for cam_name in cam_names:
            for render_layer in render_layers:
                job = dict()
                img_basename = scene_basename + '-Render_' + render_layer
                output_folder = render_folders.get_folder(img_basename, True)
                destination_folder = output_folder.ensure_version_exists(version, in_repo=True)
                job['job_name'] = self.get_job_name(project_name, scene_path, version, cam_name, render_layer)
                job['job_file'] = scene_path
                job['job_output_folder'] = destination_folder
                image_name = os.path.join(destination_folder, img_basename).replace('\\', '/')

                job['extra'] = '-rl %s -im %s -of "%s" -x %s -y %s -cam %s' % (
                    render_layer,
                    image_name,
                    image_extension,
                    image_width,
                    image_height,
                    cam_name,
                )
                jobs.append(job)
        specific_params = {
            'MAYADIGITS': ('int', 1)
        }
        specific_params.update(template_params)

        jobs_id = []
        i = 0

        while jobs[i:i+self.MAX_JOBS]:
            jobs_id = jobs_id + self.run_mpython(
                submit_job.__file__.replace('.pyc', '.py'),
                template_id=template_id, project_name=project_name,
                env=environment.get_env(None, for_rendering=True), jobs=jobs[i:i+self.MAX_JOBS],
                job_folder_path=job_folder_path, project_path=maya_project_path, frames=(first, last, step),
                priority=priority, packet_size=packet_size, pools=pools,
                dept=dept, paused=paused,
                specific_params=specific_params,
                notes=''
            )
            i += self.MAX_JOBS
        self._log('Submited', '%i Vray Job(s) for %s' % (len(jobs_id), scene_oid))
        return jobs_id

    def submit_nuke_job(
            self, template_id,
            dept, project_tools_path,
            script_object, render_folders, version,
            render_node_names,
            first, last, step, image_extension,
            environment, template_params, width, height, color_space="",
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True, all_in_one=False,
            job_path_method=JOB_PATH_METHOD.DEPARTMENT_BY_TASK
    ):
        from . import maya_render_vrak_hooker
        from .worker import submit_job

        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config

        logger = logging.getLogger('kabaret.smks_studio.muster')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API in no unicode compatible :/
        dept = str(dept)
        version = str(version)
        pools = str(pools)
        image_extension = str(image_extension)

        script_oid = str(script_object.oid())
        self._log('Creating', 'Nuke Job for ' + script_oid)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        messager("Getting scene\nprogress:10")
        script_path = str(vs_system.get_direct_read_path(script_object, revision_path=True, in_repo=True))

        vs_system.add_version_to_version(script_object, version, vs_system.get_valid_version())

        script_basename = os.path.split(script_object.path())[-1].split('.', 1)[0].split('=', 1)[-1]

        if job_path_method == self.JOB_PATH_METHOD.DEPARTMENT_BY_TASK:
            job_folder_path = self.job_folder_path(dept, script_object)
        else:
            job_folder_path = self.job_folder_path_task_by_department(dept, script_basename)

        jobs = []
        job_env = dict()
        job_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_WIDTH'] = str(width)
        job_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_HEIGHT'] = str(height)
        job_env['SMKS_RENDER_OUT_CONFIG_NAME'] = image_extension
        job_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_COLOR_SPACE'] = color_space

        i = 0
        max = len(render_node_names)

        render_images = dict()
        for render_node_name in render_node_names:
            messager("Configure Job for %r\nprogress:%r" % (render_node_name, 20 + i * 50 / max))
            img_basename = script_basename + '-Render_' + render_node_name
            output_folder = render_folders.get_folder(img_basename, True)
            destination_folder = output_folder.ensure_version_exists(version, in_repo=True)
            image_name = os.path.join(destination_folder, img_basename) + '.%04d'
            if image_extension:
                image_name += '.' + out_config.get_config_extension(image_extension)
            render_images[render_node_name] = image_name
            i += 1

        messager("Configure Jobs\nprogress:80")
        if all_in_one:
            job = dict(job_file=script_path, env=job_env.copy())
            job['job_name'] = self.get_job_name(project_name, script_basename, version, '', 'ALL-IN-ONE')
            job['job_output_folder'] = render_folders.path()

            for render_node_name, image_name in render_images.items():
                job['env']['SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)] = image_name.replace('=', EQ_TOKEN)
            jobs.append(job)
        else:
            for render_node_name, image_name in render_images.items():
                job = dict(job_file=script_path, env=job_env.copy())
                job['job_name'] = self.get_job_name(project_name, script_basename, version, '', render_node_name)
                job['job_output_folder'] = os.path.dirname(image_name)
                job['env']['SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)] = image_name.replace('=', EQ_TOKEN)
                job['extra'] = '-X ' + render_node_name
                jobs.append(job)
                img_basename = script_basename + '-Render_' + render_node_name
                output_folder = render_folders.get_folder(img_basename, True)
                folder_oid = "/".join(str(output_folder.oid()).split("/")[:-1])
                job["specific_params"] = {"SMKS_FOLDER_OID": ("string", folder_oid)}

        basename = str(script_basename + "-Render")

        specific_params = {
            "NUKE_OUTPUT_BASENAME": ("string", basename)
        }

        specific_params.update(template_params)

        jobs_id = []
        i = 0
        while jobs[i:i+self.MAX_JOBS]:
            jobs_id = jobs_id + self.run_mpython(
                submit_job.__file__.replace('.pyc', '.py'),
                template_id=template_id, project_name=project_name,
                env=job_env, jobs=jobs[i:i+self.MAX_JOBS],
                job_folder_path=job_folder_path, project_path='', frames=(first, last, step),
                priority=priority, packet_size=packet_size, pools=pools,
                dept=dept, paused=paused,
                specific_params=specific_params,
            )
            i += self.MAX_JOBS
        self._log('Submited', '%i Vray Job(s) for %s' % (len(jobs_id), script_oid))
        messager("%r Jobs Submited\nprogress:100" % len(jobs_id))
        return jobs_id

    def submit_script_job(self, edited_object, cmd, flags, dept, parent,
                          env={}, pools='SUPA_ALL',
                          priority=1, packet_size=1,
                          paused=True, job_path_method=JOB_PATH_METHOD.DEPARTMENT_BY_TASK):
        import json
        from . import maya_render_vrak_hooker
        from .worker import submit_job

        self._log('Creating', 'Script Job')

        # Muster API in no unicode compatible :/
        dept = str(dept)
        pools = str(pools)
        project_name = str(self.root().project().name())
        if job_path_method == self.JOB_PATH_METHOD.DEPARTMENT_BY_TASK:
            job_folder_path = self.job_folder_path(dept, edited_object)
        else:
            job_folder_path = self.job_folder_path_task_by_department(dept, edited_object.name())
        job_name = '%s %s' % (
            project_name,
            ' '.join(parent.oid().split('/')[3:-1])
        )
        if 'COMPUTERNAME' in env:
            del env['COMPUTERNAME']

        job = dict()
        job['job_name'] = job_name
        job['job_file'] = str(cmd.replace('/', '\\'))
        job['job_project'] = str(cmd.replace('/', '\\'))
        job['job_output_folder'] = ''

        specific_params = {
            'MAYADIGITS': ('int', 1),
            'SCRIPTFLAGS': ('string', str(flags)),
            'KABARET_CONTEXT_OID': ('string', str(self.root().project().oid())),
            'KABARET_CLUSTER_ARGS':
                ('string', json.dumps(self.root().session().cmds.Cluster.get_connection_info())),
        }

        jobs_id = self.run_mpython(
            submit_job.__file__.replace('.pyc', '.py'),
            template_id=4098, project_name=project_name,
            env=env, jobs=[job],
            job_folder_path=job_folder_path, project_path='',
            frames=(0, 1, 1), priority=priority,
            packet_size=packet_size, pools=pools,
            dept=dept, paused=paused,
            specific_params=specific_params,
            notes=''
        )
        self._log('Submited', '%i Vray Job(s) for %r' % (len(jobs_id), edited_object))
        return jobs_id

    def submit_blender_render_job(
            self, template_id, dept, asset_name,
            scene_object, render_folders, render_basename, version, engine, cam_name,
            frames, fps, image_width, image_height, format, use_scene_settings, settings_override,
            environment, template_params, layers=None, pools='SUPA_ALL', priority=1,
            packet_size=5, paused=True, job_folder_path=[], job_name_suffix=''
    ):
        from . import maya_render_vrak_hooker
        from .worker import submit_job
        import json

        logger = logging.getLogger('kabaret.smks_studio.muster')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API in no unicode compatible :/
        dept = str(dept)
        pools = str(pools)
        cam_name = str(cam_name)
        format = str(format)

        scene_oid = str(scene_object.oid())
        self._log('Creating', 'Blender Jobs for ' + scene_oid)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        messager("Getting scene\nprogress:10")
        try:
            valid_version = scene_object.get_valid_versions()[1]  # first is HEAD
        except IndexError:
            logger.error("Cannot send this scene in Muster, there is no VALID versions !")
            return

        scene_path = str(scene_object.get_version_path(version=valid_version, in_repo=True))

        vs_system.add_version_to_version(scene_object, "RENDER_" + version, vs_system.get_valid_version())

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]
        if not job_folder_path:
            job_folder_path = self.job_folder_path_task_by_department(dept, asset_name)

        # Blender render options are limited so we defined env variables which will be handled
        # by smks_studio.flow.burrow.work_files.blender.lighting.LightingContext
        jobs = []
        job_env = environment.get_env(scene_object.get_context_node(), for_rendering=True)
        job_env['SMKS_BLENDER_RENDER_FORMAT'] = str(format)
        job_env['SMKS_BLENDER_RENDER_WIDTH'] = str(image_width)
        job_env['SMKS_BLENDER_RENDER_HEIGHT'] = str(image_height)
        job_env['SMKS_BLENDER_RENDER_FPS'] = str(fps)
        job_env['SMKS_BLENDER_RENDER_ENGINE'] = engine
        job_env['SMKS_BLENDER_RENDER_CAM'] = cam_name
        job_env['SMKS_BLENDER_RENDER_SETTINGS_OVERRIDE'] = json.dumps(settings_override)
        job_env['SMKS_BLENDER_USE_SCENE_SETTINGS'] = str(use_scene_settings)
        job_env['SMKS_BLENDER_RENDER_METADATA'] = "Version : {}".format(valid_version)

        if not layers:
            layers = ['']

        for layer in layers:
            target = dict()
            render_name = layer
            messager("Configure Job for %s %s\nprogress:%r" % (cam_name, layer, 20))

            destination_folder = render_folders.ensure_version_exists(version, in_repo=True)
            target['job_name'] = self.get_job_name('', scene_path, version, '', render_name) + \
                                 job_name_suffix
            target['job_file'] = scene_path
            target['frames'] = frames
            target['job_output_folder'] = destination_folder
            target['env'] = job_env.copy()
            target['env']['SMKS_BLENDER_RENDER_LAYER'] = str(layer)

            jobs.append(target)

        specific_params = {
            'MAYADIGITS': ('int', 1),
            'BLENDEROUTPUTFILE': ('string', str(render_basename))
        }
        specific_params.update(template_params)

        messager("Submitting jobs\nprogress:%r" % 70)
        jobs_id = self.run_mpython(
            submit_job.__file__.replace('.pyc', '.py'),
            template_id=template_id, project_name=project_name,
            env=job_env, jobs=jobs,
            job_folder_path=job_folder_path, project_path='',
            priority=priority, packet_size=packet_size, pools=pools,
            dept=dept, paused=paused,
            specific_params=specific_params,
            notes=''
        )

        self._log('Submitted', '%i Blender Job(s) for %s' % (len(jobs_id), scene_oid))
        messager("Submitted\nprogress:100")
        return jobs_id

    def submit_video_conversion_job(self,
                                    job_name_prefix, version, environment, smks_folder, status, message="",
                                    pools="SUPA_ALL", priority=1000, packet_size=1, paused=False,
                                    job_folder_path=[], job_name_suffix="Video_Conversion"):
        from smks_studio.bash import execute_flow_method
        from smks_studio.flow.muster.worker import submit_job
        # Make a job to convert video on muster
        template_id = 73
        project_name = self.root().project().name()
        job_env = environment
        job = dict()
        # Set job name
        job["job_name"] = "{}_{}_V{}".format(job_name_prefix, job_name_suffix, version)

        # Set file to execute
        job_file = execute_flow_method.__file__.replace(".pyc", ".py").replace("\\", "/")
        job["job_file"] = job_file
        job["job_output_folder"] = ""

        # Set flags attribute
        specific_params = dict()

        send_render_action = smks_folder.send_to_prod_tracker
        prod_tracker_task_id = self.get_prod_tracker_task_id().get("id")
        # Validate rendered images to send it to prod tracker TODO: make it possible to send not validated images
        smks_folder.do_validate_last_version()
        specific_params["SCRIPTFLAGS"] = ("string", "{}/send_to_prod_tracker".format(send_render_action.oid()))
        # as we need the arguments to be decoded with json, we need double quotes everywhere
        # since single quotes are not json compatible (justification of why additional_flags is so messy)
        additional_flags = "\"{{\\\"prod_tracker_task_id\\\": \\\"{}\\\", \\\"status\\\": \\\"{}\\\", \\\"comment\\\": \\\"{}\\\"}}\"".format(
            prod_tracker_task_id, status, message)
        job["env"] = job_env
        job["specific_params"] = specific_params
        muster = self.root().project().muster
        muster.run_mpython(
            script_path=submit_job.__file__.replace(".pyc", ".py"),
            template_id=template_id, project_name=project_name,
            env=job_env, jobs=[job],
            job_folder_path=job_folder_path, project_path="", frames=(0, 0, 0),
            priority=priority, packet_size=packet_size, pools=pools,
            dept="", paused=paused, specific_params=specific_params,
            extra=additional_flags,
        )
