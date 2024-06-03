"""
Dispatchers package, contains abstract class to implement dispatcher utils
Used for Muster and Deadline
"""
import os
import sys

from kabaret import flow

from smks_kabaret.flow import SmksObject


class Dispatcher(SmksObject):
    class JOB_PATH_METHOD(object):
        TASK_BY_DEPARTMENT = 0
        DEPARTMENT_BY_TASK = 1

    class RENDER_STATUS(object):
        SUCCESS = 0
        TO_CHECK = 1
        ERROR = 2

    # Muster interpret '=', so we replace it to keep an actual '='
    # historical value, keep "MUSTER" for compatibility
    EQ_TOKEN = '__MUSTERENV_EQUAL__'

    _pools = flow.Param(['SUPA_ALL', 'SUPAFARM', 'NUKE'])

    @classmethod
    def compute_job_name(cls, project_name, scene_path, version, cam_name, render_name):
        scene_name = os.path.basename(scene_path).split('=')[-1]
        return '%s %s (%s) %s' % (
            project_name,
            scene_name,
            "Render " + version,
            render_name
        )

    @classmethod
    def job_folder_path(cls, project_name, dept, file_object):
        film_seq_shot = file_object.path_basename().split('-', 1)[0]
        return [project_name] + film_seq_shot.split('_') + [dept]

    @classmethod
    def job_folder_path_task_by_department(cls, project_name, dept, asset_name):
        return [project_name, dept, asset_name]

    @classmethod
    def format_frames_value_from_range(cls, first, last, step=1):
        return "%s-%sx%s" % (first, last, step)

    @classmethod
    def format_frames_value_from_list(cls, frames):
        return ','.join([str(frame) for frame in frames])

    def get_jobs_paths(self, jobs_ids):
        raise NotImplementedError()

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) <= \
                       UserType.get_level_of(UserType.LEAD_ARTIST)

    def install_api(self):
        raise NotImplementedError()

    def check_connection(self):
        raise NotImplementedError()

    def fetch_pools(self, update=False):
        raise NotImplementedError()

    @classmethod
    def process_killer(cls, process, delay=35):
        import time
        import logging

        process_time = 0
        sleep_time = 7
        end = int(delay / sleep_time)
        for i in range(1, end):
            time.sleep(sleep_time)
            process_time = process_time + sleep_time
            return_code = process.poll()
            if return_code is not None:
                logging.getLogger('kabaret.smks_studio.dispatcher').debug(
                    "Process terminate with code %r" % return_code)
                return
            logging.getLogger('kabaret.smks_studio.dispatcher').debug(
                "Process is running since %ds" % process_time)

        if process and process.poll() is None:
            logging.getLogger('kabaret.smks_studio.dispatcher').error(
                "Process %r too long, killing it" % process)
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
                    line = line.decode("latin1")
                    if 'FATAL' in str(line.upper()):
                        raise RuntimeError(line)
                    sys.stdout.write(line)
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
                raise RuntimeError(
                    "Error when executing Dispatcher:\n%s\n\n%s\n" % ('\n'.join(out), '\n'.join(errors))
                )
        return '\n'.join(out)

    def get_previous_version_path(self, render_folder, version):
        """
        Return the version which precede the given one
        :return: path of the previous render folder and the version name
        :rtype: (str, str)
        """
        vs_system = self.root().project().versioning_system()

        if not version:
            version = vs_system.get_head_version()

        if version == vs_system.get_valid_version() or version == vs_system.get_head_version():
            vs_system = self.root().project().versioning_system()
            revision = vs_system.get_version_revision(render_folder, version)
            actual_version = [
                ver for ver in vs_system.get_revision_versions(render_folder, revision)
                if ver != version
            ]
            actual_version = actual_version[-1]
        else:
            actual_version = version

        all_versions = sorted(v for v in vs_system.get_versions(render_folder) if v[-1].isdigit())
        index = all_versions.index(actual_version)
        if index == 0:
            return "", ""

        previous = all_versions[index-1]
        destination_folder = render_folder.ensure_version_exists(previous, in_repo=True)
        return destination_folder, previous

    def get_versioned_path(self, render_folder, version, message=""):
        """
        Return the path of the version, if version is empty, create a new version
        and return the path this new version
        :return: path of the version folder and the version name
        :rtype: (str, str)
        """
        vs_system = self.root().project().versioning_system()

        if version:
            if version == vs_system.get_valid_version() or version == vs_system.get_head_version():
                vs_system = self.root().project().versioning_system()
                revision = vs_system.get_version_revision(render_folder, version)
                actual_version = [
                    ver for ver in vs_system.get_revision_versions(render_folder, revision)
                    if ver != version
                ]
                actual_version = actual_version[-1]
            else:
                actual_version = version
        else:
            actual_version = render_folder.compute_new_version()

        destination_folder = render_folder.ensure_version_exists(
            actual_version, in_repo=True, message=message
        )
        return destination_folder, actual_version

    def submit_vray_job(
            self,
            template_id, dept, project_tools_path,
            scene_object, render_folders, version, maya_project_path,
            render_eids, cam_names, vrak_render_layer,
            first, last, step, image_extension, image_width, image_height, environment,
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True,
            inherit_previous_render=False, job_start_callback_oid="", job_end_callback_oid=""
    ):
        """
        Submit Maya Vray Rendering job
        :param template_id:
        :param dept:
        :param project_tools_path:
        :param scene_object:
        :param vrak_object:
        :param render_folders:
        :param version:
        :param maya_project_path:
        :param render_eids:
        :param cam_names:
        :param vrak_render_layer:
        :param first:
        :param last:
        :param step:
        :param image_extension:
        :param image_width:
        :param image_height:
        :param environment:
        :param pools:
        :param priority:
        :param packet_size:
        :param paused:
        :param inherit_previous_render:
        :param job_start_callback_oid:
        :param job_end_callback_oid:
        :return: list of jobs ids
        """
        raise NotImplementedError()

    def submit_nuke_job(
            self, template_id,
            dept, project_tools_path,
            script_object, render_folders, version, render_node_names,
            first, last, step, image_extension,
            environment, width, height, override_job_error_limit, job_error_limit, color_space="",
            pools='SUPA_ALL', priority=1, packet_size=5, paused=True, all_in_one=False,
            job_folder_path=None, job_name_prefix="", job_name_suffix="",
            job_start_callback_oid="", job_end_callback_oid="",
    ):
        """
        Submit Nuke job
        :param job_name_prefix:
        :param job_name_suffix:
        :param template_id:
        :param dept:
        :param project_tools_path:
        :param script_object:
        :param render_folders:
        :param version:
        :param render_node_names:
        :param first:
        :param last:
        :param step:
        :param image_extension:
        :param environment:
        :param width:
        :param height:
        :param color_space:
        :param pools:
        :param priority:
        :param packet_size:
        :param paused:
        :param all_in_one:
        :param job_path_method:
        :param job_end_callback_oid:
        :param job_start_callback_oid:
        :param override_job_error_limit:
        :param job_error_limit:
        :return: list of jobs ids
        """
        raise NotImplementedError()

    def submit_script_job(self, edited_object, cmd, flags, dept, parent,
                          env={}, pools='SUPA_ALL',
                          priority=1, packet_size=1,
                          paused=True, job_path_method=JOB_PATH_METHOD.DEPARTMENT_BY_TASK):
        """
        Submit python script job
        :param edited_object:
        :param cmd:
        :param flags:
        :param dept:
        :param parent:
        :param env:
        :param pools:
        :param priority:
        :param packet_size:
        :param paused:
        :param job_path_method:
        :return: list of jobs ids
        """
        raise NotImplementedError()

    def submit_blender_render_job(
            self, dept,
            scene_object, render_folders, render_basename, version, engine, cam_name,
            frames, fps, image_width, image_height, format, use_scene_settings, settings_override,
            environment, layers=None, pools='SUPA_ALL', priority=1,
            packet_size=5, paused=True, job_folder_path=[], job_name_prefix='', job_name_suffix='',
            job_start_callback_oid="", job_end_callback_oid=""
    ):
        """
        Submit Blender rendering job
        :param dept:
        :param scene_object:
        :param render_folders:
        :param render_basename:
        :param version:
        :param engine:
        :param cam_name:
        :param frames:
        :param fps:
        :param image_width:
        :param image_height:
        :param format:
        :param use_scene_settings:
        :param settings_override:
        :param environment:
        :param layers:
        :param pools:
        :param priority:
        :param packet_size:
        :param paused:
        :param job_folder_path:
        :param job_name_prefix:
        :param job_name_suffix:
        :param job_end_callback_oid:
        :param job_start_callback_oid:
        :return: list of jobs ids
        """
        raise NotImplementedError()

    def submit_renderman_render_job(
            self, dept,
            scene_object, render_folders, render_basename, version, engine, cam_name,
            frames, fps, image_width, image_height, format, use_scene_settings, settings_override,
            environment, layers=None, pools='SUPA_ALL', priority=1,
            packet_size=5, paused=True, job_folder_path=[], job_name_prefix='', job_name_suffix='',
            job_start_callback_oid="", job_end_callback_oid=""
    ):
        """
        Submit Renderman standalone rendering job
        :param dept:
        :param scene_object:
        :param render_folders:
        :param render_basename:
        :param version:
        :param engine:
        :param cam_name:
        :param frames:
        :param fps:
        :param image_width:
        :param image_height:
        :param format:
        :param use_scene_settings:
        :param settings_override:
        :param environment:
        :param layers:
        :param pools:
        :param priority:
        :param packet_size:
        :param paused:
        :param job_folder_path:
        :param job_name_prefix:
        :param job_name_suffix:
        :param job_end_callback_oid:
        :param job_start_callback_oid:
        :return: list of jobs ids
        """
        raise NotImplementedError()

    def submit_maya_render_job(
        self, renderer, dept, scene_object, render_folders, render_basename,
        version, cam_name, layers, frames, frame_rate, image_width, image_height,
        file_format, environment, pools, priority, packet_size, paused, override_job_error_limit, job_error_limit,
        job_folder_path=None, job_name_prefix="", job_name_suffix="",
        inherit_previous_render=False, job_start_callback_oid="", job_end_callback_oid=""
    ):
        """
        Submit Maya generic rendering job
        :param renderer: renderer name: "Arnold", "Renderman", "YoloRender", ...
        :param dept:
        :param scene_object:
        :param render_folders:
        :param render_basename:
        :param version:
        :param cam_name:
        :param layers:
        :param frames:
        :param frame_rate:
        :param image_width:
        :param image_height:
        :param file_format:
        :param environment:
        :param pools:
        :param priority:
        :param list[str] job_folder_path: if dispatcher can organize jobs
        as hierarchy, this param tell in which folder hierarchy the job
        will be stored
        :param packet_size:
        :param paused:
        :param override_job_error_limit:
        :param job_error_limit:
        :param job_name_prefix:
        :param job_name_suffix:
        :param bool inherit_previous_render: if True, the submit must copy previous
        rendered images into the new folders
        :param job_end_callback_oid:
        :param job_start_callback_oid:
        :return: list of jobs ids
        """
        raise NotImplementedError()

    def submit_kabaret_process(
            self, job_name, dept, function_oid, parameters_dict,
            environment, pools='SUPA_ALL', priority=1,
            paused=True, job_folder_path=[],
            job_start_callback_oid="", job_end_callback_oid=""
    ):
        """
        Submit a Kabaret process, it will run a kabaret bash session which run
        the function defined by function_oid
        :param dept:
        :param function_oid:
        :param parameters_dict:
        :param environment:
        :param pools:
        :param priority:
        :param paused:
        :param job_folder_path:
        :param job_name:
        :param job_start_callback_oid:
        :param job_end_callback_oid:
        """
        raise NotImplementedError()

    def get_job_status(self, job_id):
        """
        Analyse job to know how it
        :param job_id: the job id which allow to retrieve it in the dispatcher
        :return: a RENDER_STATUS value and a  describing the status
        :rtype: int, str
        """
        raise NotImplementedError()

    def get_job_info(self, job_id):
        """
        make a dict containing some job info
        may contain "name", "output_folder" and "output_folder_oid"
        :param job_id: id to use to get the job from the dispatcher API
        :rdict: dict
        """
        raise NotImplementedError()


class Dispatcher_MIXIN(object):
    """
    Mixin for classes related to Dispatcher, it give a method to retrieve the dispatcher object
    (Muster, Deadline, ...) and add an icon according to this dispatcher
    """

    def __init__(self, *args, **kwargs):
        super(Dispatcher_MIXIN, self).__init__(*args, **kwargs)
        self._icon = ""
        self._dispatcher = None

    def get_dispatcher(self):
        if not self._dispatcher:
            project = self.root().project()
            try:
                self._dispatcher = project.dispatcher()
            except (AttributeError, TypeError):
                self._dispatcher = project.muster
        return self._dispatcher

    def _fill_ui(self, ui):
        super(Dispatcher_MIXIN, self)._fill_ui(ui)
        if not self._icon:
            self._icon = self.get_dispatcher().ICON
        ui["icon"] = self._icon



