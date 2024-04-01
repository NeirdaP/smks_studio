"""
This module contains utils for Muster management
"""

import getpass
import logging
import os
import subprocess
# lib imports
import sys

import kabaret.flow as flow

from smks_studio.utils import color
from .. import Dispatcher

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
            raise RuntimeError("Cannot find Muster")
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
        return (str(self.root().session().cmds.Flow.current_user()["account_name"]),
                str(self.password_mode.get_password()))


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


class Muster(Dispatcher):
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

    def install_api(self):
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
        from smks_studio.flow.common.dispatcher.muster.worker import fetch_pools
        if update:
            pools = self.run_mpython(fetch_pools.__file__.replace('.pyc', '.py'))
            if pools:
                self._pools.set(pools)
        return self._pools.get()

    def check_connection(self):
        from smks_studio.flow.common.dispatcher.muster.worker import check_connection
        return self.run_mpython(check_connection.__file__.replace('.pyc', '.py'))

    def get_session_params(self):
        username, password = self.config.get_user_and_password()
        return {
            'host': str(self.config.server_address.get()),
            'port': int(self.config.server_port.get()),
            'username': str(username),
            'password': str(password)
        }

    def compute_job_name(self, project_name, scene_path, version, cam_name, render_name):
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
        from smks_studio.flow.common.dispatcher.muster.worker import jobs_paths
        return self.run_mpython(jobs_paths.__file__.replace('.pyc', '.py'), ids)

    def dict_to_env_str(self, env):
        IS_MUSTER9 = True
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

    def run_mpython(self, script_path, *args, **kwargs):
        import json
        from smks_studio.flow.common.dispatcher.muster.worker import muster_worker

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

    def make_base_muster_params(
            self, environment, job_start_callback_oid, job_end_callback_oid
    ):
        import json
        kabaret_args = json.dumps(self.root().session().cmds.Cluster.get_connection_info())
        return {
            "KABARET_CLUSTER_ARGS": ("string", kabaret_args),
            "ENV_OID": ("string", environment.oid() if environment else ""),
            "START_CALLBACK_OID": ("string", job_start_callback_oid),
            "END_CALLBACK_OID": ("string", job_end_callback_oid)
        }

    def submit_vray_job(self, template_id, dept, project_tools_path, scene_object,
                        render_folders, version, maya_project_path, render_eids, cam_names,
                        vrak_render_layer, first, last, step, image_extension, image_width,
                        image_height, environment, pools='SUPA_ALL', priority=1, packet_size=5,
                        paused=True, inherit_previous_render=False, job_start_callback_oid="",
                        job_end_callback_oid=""):
        from . import maya_render_vrak_hooker
        from .worker import submit_job

        logger = logging.getLogger('kabaret.smks_studio.muster')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API is no unicode compatible :/
        dept = str(dept)
        version = str(version)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        render_eids = [str(i) for i in render_eids]
        cam_names = [str(i) for i in cam_names]
        image_extension = str(image_extension)

        scene_oid = str(scene_object.oid())

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        messager("Getting scene\nprogress:10")
        scene_path = str(vs_system.get_direct_read_path(scene_object, revision_path=True, in_repo=True))
        vrak_path = str(vs_system.get_direct_read_path(vrak_object))

        vs_system.add_version_to_version(scene_object, version, vs_system.get_valid_version())
        vs_system.add_version_to_version(vrak_object, version, vs_system.get_valid_version())

        scene_name = os.path.basename(scene_path)
        job_folder_path = self.job_folder_path(project_name, dept, scene_object)

        jobs = []
        i = 0
        max = len(cam_names) * len(render_eids)
        for cam_name in cam_names:
            for render_eid in render_eids:
                messager("Configure Job for %r %r\nprogress:%r" % (cam_name, render_eid, 20 + i * 50.0 / max))
                target = dict()
                render_name = render_eid.rsplit('/', 1)[-1]
                output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                    scene_name, render_name, True
                )
                img_basename = os.path.basename(output_folder.path())

                destination_folder, layer_version = self.get_versioned_path(output_folder, version)

                pre_render_cmd = maya_render_vrak_hooker.get_muster_pre_render_cmd(
                    vrak_path, render_eid, project_name, project_tools_path,
                )
                target['job_name'] = self.compute_job_name(project_name, scene_path, version, cam_name, render_name)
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
        specific_params = self.make_base_muster_params(
            environment, job_start_callback_oid, job_end_callback_oid
        )
        jobs_id = []
        i = 0

        while jobs[i:i + self.MAX_JOBS]:
            messager("Submitting jobs\nprogress:%r" % (70 + i * 30 / len(jobs)))
            jobs_id = jobs_id + self.run_mpython(
                submit_job.__file__.replace('.pyc', '.py'),
                template_id=template_id, project_name=project_name,
                env=environment.get_env(None, for_rendering=True), jobs=jobs[i:i + self.MAX_JOBS],
                job_folder_path=job_folder_path, project_path=maya_project_path, frames=(first, last, step),
                priority=priority, packet_size=packet_size, pools=pools,
                dept=dept, paused=paused,
                specific_params=specific_params,
                notes=''
            )
            i += self.MAX_JOBS
        messager("Submited\nprogress:100")
        return jobs_id

    def submit_mental_ray_job(
            self,
            template_id, dept, project_tools_path,
            scene_object, render_folders, version, maya_project_path,
            cam_names, render_layers, first, last, step, image_extension,
            image_width, image_height, environment,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True,
            inherit_previous_render=False,
            job_start_callback_oid="", job_end_callback_oid=""
    ):
        from .worker import submit_job

        # Muster API is no unicode compatible :/
        dept = str(dept)
        version = str(version)
        maya_project_path = str(maya_project_path)
        pools = str(pools)
        cam_names = [str(i) for i in cam_names]
        image_extension = str(image_extension)

        scene_oid = str(scene_object.oid())

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        scene_path = str(vs_system.get_direct_read_path(scene_object))

        vs_system.add_version_to_version(scene_object, version, vs_system.get_valid_version())

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]
        job_folder_path = self.job_folder_path(project_name, dept, scene_object)

        jobs = []
        for cam_name in cam_names:
            for render_layer in render_layers:
                job = dict()
                img_basename = scene_basename + '-Render_' + render_layer
                output_folder = render_folders.get_render_folder(img_basename, True)

                destination_folder, layer_version = self.get_versioned_path(output_folder, version)

                job['job_name'] = self.compute_job_name(project_name, scene_path, version, cam_name, render_layer)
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
        specific_params = self.make_base_muster_params(
            environment, job_start_callback_oid, job_end_callback_oid
        )

        jobs_id = []
        i = 0

        while jobs[i:i + self.MAX_JOBS]:
            jobs_id = jobs_id + self.run_mpython(
                submit_job.__file__.replace('.pyc', '.py'),
                template_id=template_id, project_name=project_name,
                env=environment.get_env(None, for_rendering=True), jobs=jobs[i:i + self.MAX_JOBS],
                job_folder_path=job_folder_path, project_path=maya_project_path, frames=(first, last, step),
                priority=priority, packet_size=packet_size, pools=pools,
                dept=dept, paused=paused,
                specific_params=specific_params,
                notes=''
            )
            i += self.MAX_JOBS
        return jobs_id

    def submit_nuke_job(self, template_id, dept, project_tools_path, script_object, render_folders,
                        version, render_node_names, first, last, step, image_extension, environment,
                        width, height, color_space="", pools='SUPA_ALL', priority=1, packet_size=5,
                        paused=True, all_in_one=False,
                        job_path_method=Dispatcher.JOB_PATH_METHOD.DEPARTMENT_BY_TASK,
                        job_name_prefix="", job_name_suffix="",
                        job_start_callback_oid="", job_end_callback_oid=""):
        from .worker import submit_job

        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config

        logger = logging.getLogger('kabaret.smks_studio.muster')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API is no unicode compatible :/
        dept = str(dept)
        version = str(version)
        pools = str(pools)
        image_extension = str(image_extension)

        script_oid = str(script_object.oid())

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        messager("Getting scene\nprogress:10")
        script_path = str(vs_system.get_direct_read_path(script_object, revision_path=True, in_repo=True))

        vs_system.add_version_to_version(script_object, version, vs_system.get_valid_version())

        script_basename = os.path.split(script_object.path())[-1].split('.', 1)[0].split('=', 1)[-1]

        if job_path_method == self.JOB_PATH_METHOD.DEPARTMENT_BY_TASK:
            job_folder_path = self.job_folder_path(project_name, dept, script_object)
        else:
            job_folder_path = self.job_folder_path_task_by_department(project_name, dept, script_basename)

        jobs = []
        job_env = dict()
        job_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_WIDTH'] = str(width)
        job_env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_HEIGHT'] = str(height)
        job_env['SMKS_RENDER_OUT_CONFIG_NAME'] = image_extension
        job_env['SMKS_NUKE_RENDER_OUT_COLOR_SPACE'] = color_space

        i = 0
        max = len(render_node_names)

        render_images = dict()
        for render_node_name in render_node_names:
            messager("Configure Job for %r\nprogress:%r" % (render_node_name, 20 + i * 50 / max))

            output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                script_basename, render_node_name, True
            )
            img_basename = os.path.basename(output_folder.path())

            destination_folder, layer_version = self.get_versioned_path(output_folder, version)

            image_name = os.path.join(destination_folder, img_basename) + '.%04d'
            if image_extension:
                image_name += '.' + out_config.get_config_extension(image_extension)
            render_images[render_node_name] = image_name
            i += 1

        messager("Configure Jobs\nprogress:80")
        if all_in_one:
            job = dict(job_file=script_path, env=job_env.copy())
            job['job_name'] = self.compute_job_name(project_name, script_basename, version, '', 'ALL-IN-ONE')
            job['job_output_folder'] = render_folders.path()

            for render_node_name, image_name in render_images.items():
                job['env']['SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)] = image_name.replace('=', EQ_TOKEN)
            jobs.append(job)
        else:
            for render_node_name, image_name in render_images.items():
                job = dict(job_file=script_path, env=job_env.copy())
                job['job_name'] = self.compute_job_name(project_name, script_basename, version, '', render_node_name)
                job['job_output_folder'] = os.path.dirname(image_name)
                job['env']['SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)] = image_name.replace('=', EQ_TOKEN)
                job['extra'] = '-X ' + render_node_name
                jobs.append(job)
                img_basename = script_basename + '-Render_' + render_node_name
                output_folder = render_folders.get_render_folder(img_basename, True)
                folder_oid = "/".join(str(output_folder.oid()).split("/")[:-1])
                job["specific_params"] = {"SMKS_FOLDER_OID": ("string", folder_oid)}

        basename = str(script_basename + "-Render")

        specific_params = {
            "NUKE_OUTPUT_BASENAME": ("string", basename)
        }

        jobs_id = []
        i = 0
        while jobs[i:i + self.MAX_JOBS]:
            jobs_id = jobs_id + self.run_mpython(
                submit_job.__file__.replace('.pyc', '.py'),
                template_id=template_id, project_name=project_name,
                env=job_env, jobs=jobs[i:i + self.MAX_JOBS],
                job_folder_path=job_folder_path, project_path='', frames=(first, last, step),
                priority=priority, packet_size=packet_size, pools=pools,
                dept=dept, paused=paused,
                specific_params=specific_params,
            )
            i += self.MAX_JOBS
        messager("%r Jobs Submited\nprogress:100" % len(jobs_id))
        return jobs_id

    def submit_script_job(self, edited_object, cmd, flags, dept, parent,
                          env={}, pools='SUPA_ALL',
                          priority=1, packet_size=1,
                          paused=True, job_path_method=Dispatcher.JOB_PATH_METHOD.DEPARTMENT_BY_TASK):
        import json
        from .worker import submit_job

        # Muster API is no unicode compatible :/
        dept = str(dept)
        pools = str(pools)
        project_name = str(self.root().project().name())
        if job_path_method == self.JOB_PATH_METHOD.DEPARTMENT_BY_TASK:
            job_folder_path = self.job_folder_path(project_name, dept, edited_object)
        else:
            job_folder_path = self.job_folder_path_task_by_department(project_name, dept, edited_object.name())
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
        return jobs_id

    def submit_blender_render_job(self, dept, scene_object, render_folders, render_basename, version, engine, cam_name,
                                  frames, fps, image_width, image_height, format, use_scene_settings, settings_override,
                                  environment, layers=None, pools='SUPA_ALL', priority=1, packet_size=5, paused=True,
                                  job_folder_path=[], job_name_prefix='', job_name_suffix='', job_start_callback_oid="",
                                  job_end_callback_oid=""):
        from .worker import submit_job
        import json

        logger = logging.getLogger('kabaret.smks_studio.muster')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API is no unicode compatible :/
        dept = str(dept)
        pools = str(pools)
        cam_name = str(cam_name)
        format = str(format)

        scene_oid = str(scene_object.oid())

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Set the version on the files we render:
        messager("Getting scene\nprogress:10")
        try:
            valid_version = scene_object.get_valid_versions()[1]  # first is HEAD
        except IndexError:
            logger.error(
                "Cannot send this scene in {}, there is no VALID versions !".format(self.name()))
            return

        scene_path = str(scene_object.get_version_path(version=valid_version, in_repo=True))

        vs_system.add_version_to_version(scene_object, "RENDER_" + version, vs_system.get_valid_version())

        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]
        if not job_folder_path:
            job_folder_path = self.job_folder_path_task_by_department(project_name, dept, asset_name)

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

            destination_folder, layer_version = self.get_versioned_path(render_folders, version)

            target['job_name'] = self.compute_job_name('', scene_path, version, '', render_name) + \
                                 job_name_suffix
            target['job_file'] = scene_path
            target['frames'] = frames
            target['job_output_folder'] = destination_folder
            target['env'] = job_env.copy()
            target['env']['SMKS_BLENDER_RENDER_LAYER'] = str(layer)

            jobs.append(target)

        specific_params = self.make_base_muster_params(
            environment, job_start_callback_oid, job_end_callback_oid
        )
        specific_params.update({
            'MAYADIGITS': ('int', 1),
            'BLENDEROUTPUTFILE': ('string', str(render_basename))
        })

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

        messager("Submitted\nprogress:100")
        return jobs_id

    def submit_kabaret_process(self, job_name, dept, function_oid, parameters_dict, environment,
                               pools='SUPA_ALL', priority=1, paused=True, job_folder_path=[],
                               job_start_callback_oid="", job_end_callback_oid=""):
        import json
        import smks_studio
        from smks_studio.bash import execute_flow_method
        from .worker import submit_job
        # Make a job to convert video on muster
        template_id = 73

        project_name = str(self.root().project().name())

        job = dict()
        # Set job name
        job["job_name"] = job_name

        # Set file to execute
        local_repo_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        server_repo_path = os.path.abspath(
            os.path.join(self.root().project().smks_repo_path.get(), "smks_studio_home", "python")
        )

        job_file = execute_flow_method.__file__.replace(".pyc", ".py")
        job_file = job_file.replace(local_repo_path, server_repo_path).replace("\\", "/")
        job["job_file"] = job_file
        job["job_output_folder"] = ""

        # Set flags attribute
        specific_params = dict()

        function_params = json.dumps(parameters_dict)

        specific_params["SCRIPTFLAGS"] = (
            "string", "{} \"{}\"".format(function_oid, function_params.replace('"', '\\"'))
        )
        job["specific_params"] = specific_params

        server_repo_path = os.path.join(
            os.path.abspath(self.root().project().smks_repo_path.get()),
            "smks_studio_home", "python"
        )
        environment["PYTHONPATH"] = server_repo_path

        jobs_id = self.run_mpython(
            script_path=submit_job.__file__.replace(".pyc", ".py"),
            template_id=template_id, project_name=project_name,
            env=environment, jobs=[job],
            job_folder_path=job_folder_path, project_path="", frames=(0, 0, 0),
            priority=priority, packet_size=1, pools=pools,
            dept="", paused=paused, specific_params=specific_params,
        )
        return jobs_id

    def get_job_status(self, job_id):
        MClientAPI, session = self.install_api()

        # Get the job's dispatcher
        job = MClientAPI.MJob()
        # Here the 'job' parameter will be filled by the GetJob function
        # (This is a C++ mentality)
        MClientAPI.GetJob(session, job, job_id)

        # Get job's chunks
        # Same as the job, we create an empty list of MChunks, that will be filled by the GetChunks function
        chunk_list = MClientAPI.MChunks()
        MClientAPI.GetChunks(session, job_id, 0, chunk_list)
        chunks_statuses = []
        message = ""
        render_path = job.attributeGetString("output_folder")
        basename = os.path.basename(render_path)

        # Get job's process time and add it to message
        process_time = job.getProcessingTime()
        seconds = int(process_time % 60)
        minutes = int(process_time / 60)
        hours = int(minutes / 60)

        message += "Process time: "

        if hours:
            message += "{:02d}h".format(hours)
        if minutes:
            message += "{:02d}m".format(minutes)
        message += "{:02d}s<br/>".format(seconds)

        # Get the chunks statuses and add them to message
        for chunk in chunk_list:
            status = chunk.getStatus()
            chunks_statuses.append(status)

        completed_int = MClientAPI.MChunk.kChunkStatusCompleted
        warning_int = MClientAPI.MChunk.kChunkStatusWarning
        error_int = MClientAPI.MChunk.kChunkStatusError

        completed_count = chunks_statuses.count(completed_int)
        warning_count = chunks_statuses.count(warning_int)
        error_count = chunks_statuses.count(error_int)

        if completed_count or warning_count or error_count:
            message += "<ul>"

        if completed_count:
            message += "<li> {} chunks <font style='color:{}'> <b> Successful </b> </font> <br/></li>" \
                .format(completed_count, color.VALID_COLOR)
        if warning_count:
            message += "<li> {} chunks <font style='color:{}'> <b> Completed with warnings </b> <font/> <br/></li>" \
                .format(warning_count, color.WARNING_COLOR)

        if error_count:
            message += "<li> {} chunks <font style='color:{}'>" \
                       " <b> Completed with errors </b> <font/> " \
                       "<br/></li>".format(error_count, color.ERROR_COLOR)

        if completed_count or warning_count or error_count:
            message += "</ul>"

        # Check for missing and empty frames
        frame_ranges = job.GetFrameRanges()
        total_frames = 0
        for frame_range in frame_ranges:
            start_frame = int(frame_range.GetStartFrame())
            end_frame = int(frame_range.GetEndFrame())
            total = end_frame - start_frame + 1
            total_frames += total

        # We need the base name of rendered frames to check for missing frames
        rendered_frame_count = len([i for i in os.listdir(render_path) if i.startswith(basename)])
        # Adapt production tracker task status
        status = 0
        if rendered_frame_count == 0:
            status = self.RENDER_STATUS.ERROR
        elif rendered_frame_count % total_frames == 0:  # multi pass = nb_pass x frames
            status = self.RENDER_STATUS.TO_CHECK
        else:
            status = self.RENDER_STATUS.ERROR
        return status, message

    def get_job_info(self, job_id):
        MClientAPI, session = self.install_api()

        # Get the job's dispatcher
        job = MClientAPI.MJob()
        MClientAPI.GetJob(session, job, job_id)

        result = dict()
        result["name"] = job.getName()
        result["output_folder"] = job.attributeGetString("output_folder")
        result["output_folder_oid"] = job.attributeGetString("SMKS_FOLDER_OID")

        return result
