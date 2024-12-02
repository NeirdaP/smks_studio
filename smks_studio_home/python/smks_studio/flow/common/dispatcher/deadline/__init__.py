import json
import logging
import os
import subprocess
import threading

import sys
import time

from kabaret import flow

from kabaret.app.session import KabaretSession
from smks_kabaret.flow import SmksAction
from smks_kabaret.flow.actors import SmksFlow
from smks_kabaret.flow.cluster import ClusterWithCredentials
from smks_studio.utils.file import copy_folder
from .. import Dispatcher


class OpenMonitor(SmksAction):
    """
    Open Deadline Monitor which manage jobs and machines
    """

    ICON = "deadline"

    _deadline = flow.Parent()

    def run(self, button):
        import subprocess
        import os
        bin_folder = os.path.join(self._deadline.client_path.get(), "bin")

        environ = dict((key, value) for key, value in os.environ.items() if 'py' not in key.lower())        
        subprocess.Popen(["deadlinemonitor",
            "-imageviewer1", "C:/software/OpenRV/bin/rv.exe",
            "-imageviewerargs1", "{SEQ#}",
            "-imageviewername1", "RV",
            "-preferredviewer", "1"],
            cwd=bin_folder, shell=True, env=environ)
        time.sleep(2)

        try:
            import smks_studio.utils.windows as windows_utils
            windows_utils.run_show_window("Deadline Monitor")
        except Exception as e:
            self.logger.debug(str(e))


class Deadline(Dispatcher):
    """
    Deadline Manager, contains utils to submit jobs and get some info about them

    please see https://www.notion.so/supamonks/Deadline-7816887f417040629f6ea05e2112b01e
    for more details
    """

    ICON = "deadline"

    repository_path = flow.Param(r"\\supa-dispatch.supamonks.lan\deadlinerepository10")
    client_path = flow.Computed()
    open_monitor = flow.Child(OpenMonitor).ui(label="Open Deadline Monitor")

    def compute_child_value(self, child_value):
        if child_value is self.client_path:
            install_paths = [
                os.getenv("PROGRAMFILES"), os.getenv("PROGRAMFILES(X86)"),
                "C:\\software", "C:\\", "E:\\", "I:\\bin"
            ]
            for install_path in install_paths:
                if os.path.isdir(os.path.join(install_path, "Thinkbox", "Deadline10", "bin")):
                    self.client_path.set(os.path.join(install_path, "Thinkbox", "Deadline10"))
                    return
            self.client_path.set("Cannot Find Deadline Client !")

    def check_connection(self):
        return len(os.listdir(self.repository_path.get())) > 0

    def fetch_pools(self, update=False):
        """
        in Deadline we use "groups" to dispatch job, the Deadline "pools"
        are used to prioritize workers over projects
        :param update:
        """
        from .deadline_command import fetch_groups
        return [g.upper() for g in fetch_groups(self.client_path.get())]

    def ensure_pool_exists(self, pool):
        """
        Create pool if not exists
        """
        from .deadline_command import ensure_pool_exists
        return ensure_pool_exists(self.client_path.get(), pool.lower())

    def ensure_group_exists(self, group):
        """
        Create pool if not exists
        """
        from .deadline_command import ensure_group_exists
        return ensure_group_exists(self.client_path.get(), group.lower())

    def get_machines_in_group_and_pool(self, group, pool):
        """
        Create pool if not exists
        """
        from .deadline_command import get_machines_in_group_and_pool
        return get_machines_in_group_and_pool(self.client_path.get(), group.lower(), pool.lower())

    def get_jobs_paths(self, jobs_ids):
        from .deadline_command import get_jobs_names
        return [
            "{}/{}".format(self.root().project().name(), name)
            for name in get_jobs_names(self.client_path.get(), jobs_ids)
        ]

    def get_api_path(self):
        return os.path.join(self.repository_path.get(), "api", "python")

    def install_api(self):
        path = self.get_api_path()
        if path not in sys.path:
            self.logger.debug("Installing Deadline API from {}".format(path))
            sys.path.append(path)

        return Deadline

    def make_job_files(
            self, plugin_name, job_name, source_file, destination_path, destination_oid,
            frames, pool, group, job_path, department, priority, packet_size, job_env,
            job_specific_params, job_start_callback_oid, job_end_callback_oid,
            paused=True, comment="", override_job_error_limit=True, job_error_limit=40
    ):
        """
        To submit jobs with deadlinecommand, we can use some configuration files to describe the
        job to submit. This function make well-formatted files with the necessary info to create
        a new job. It returns two file path, one describing generic job parameters such as
        name, pool, priority, source, destination... and the other describing DCC specific
        parameters like layer name, extra arguments...

        for more information, please see
        https://docs.thinkboxsoftware.com/products/deadline/10.1/1_User%20Manual/manual/manual-submission.html
        """
        import tempfile

        import smks_studio

        job_info_file = tempfile.NamedTemporaryFile(suffix="job_info.job", delete=False).name
        plugin_info_file = tempfile.NamedTemporaryFile(suffix="plugin_info.job", delete=False).name

        current_repo_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        server_repo_path = os.path.join(
            os.path.abspath(self.root().project().smks_repo_path.get()),
            "smks_studio_home", "python"
        )

        self_dirname = os.path.dirname(__file__)

        pre_script = os.path.join(self_dirname, "job_start_callback_script.py") \
            .replace(current_repo_path, server_repo_path)
        post_script = os.path.join(self_dirname, "job_end_callback_script.py") \
            .replace(current_repo_path, server_repo_path)

        if not os.path.isfile(pre_script):
            pre_script = ""
        if not os.path.isfile(post_script):
            post_script = ""

        group = group.lower()

        self.ensure_pool_exists(pool)
        self.ensure_group_exists(group)
        if not self.get_machines_in_group_and_pool(group, pool):
            self.logger.warning("There is no machines for {}/{}".format(pool, group))

        content = [
            "Plugin={}\n".format(plugin_name),
            "Name={}\n".format(job_name),
            "SceneFile={}\n".format(source_file),
            "OutputDirectory0={}\n".format(destination_path),
            "BatchName={}\n".format(' '.join(job_path)),
            "Frames={}\n".format(frames),
            "Pool={}\n".format(pool),
            "Department={}\n".format(department),
            "Group={}\n".format(group.lower()),
            "Priority={}\n".format(max(min(priority, 100), 0)),
            "ChunkSize={}\n".format(packet_size),
            "ExtraInfoKeyValue0=smks_folder_oid={}\n".format(destination_oid),
            "ExtraInfoKeyValue1=output_folder={}\n".format(destination_path),
            "Comment={}\n".format(comment),
            "OverrideJobFailureDetection={}\n".format("true" if override_job_error_limit else "false"),
            "FailureDetectionJobErrors={}\n".format(job_error_limit)
        ]

        for i, folder in enumerate(job_path):
            content.append("ExtraInfo{}={}\n".format(i, folder))

        if job_start_callback_oid:
            content += [
                "ExtraInfoKeyValue2=job_start_callback_oid={}\n".format(job_start_callback_oid),
                "PreJobScript={}\n".format(pre_script),
            ]

        if job_end_callback_oid:
            content += [
                "ExtraInfoKeyValue3=job_end_callback_oid={}\n".format(job_end_callback_oid),
                "PostJobScript={}\n".format(post_script),
            ]

        if paused:
            content.append("InitialStatus=Suspended\n")

        for i, key_value in enumerate(job_env.items()):
            content.append("EnvironmentKeyValue{}={}={}\n".format(i, key_value[0], key_value[1]))

        with open(job_info_file, 'w') as fp:
            fp.writelines(content)

        content = [
            "OutputDirectory={}\n".format(destination_path),
        ]

        for key, value in job_specific_params.items():
            content.append("{}={}\n".format(key, value))

        content.append("SmksPythonPath={}\n".format(
            server_repo_path
        ))

        with open(plugin_info_file, 'w') as fp:
            fp.writelines(content)

        return job_info_file, plugin_info_file

    def compute_job_name(
        self, project_name, scene_path, version, cam_name, render_name, scene_version=""
    ):
        scene_name = os.path.basename(scene_path).split('=')[-1]
        return '%s.%s %s' % (
            scene_name.split('.', 1)[0],
            scene_version,
            render_name
        )

    def submit_blender_render_job(self, dept, scene_object, render_folders, render_basename, version, engine, cam_name,
                                  frames, fps, image_width, image_height, format, use_scene_settings, settings_override,
                                  environment, layers=None, pools='SUPA_ALL', priority=1, packet_size=5, paused=True,
                                  job_folder_path=[], job_name_prefix='', job_name_suffix='', job_start_callback_oid="",
                                  job_end_callback_oid=""):
        from .deadline_command import submit_jobs
        import json

        if job_folder_path is None:
            job_folder_path = []

        logger = logging.getLogger('kabaret.smks_studio.dispatcher')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Dispatcher are not unicode compatible :/
        dept = str(dept)
        cam_name = str(cam_name)
        format = str(format)

        # in deadline, we manage "pool" as "group"
        # and pool is used to separate projects
        # see https://www.awsthinkbox.com/tutorial/demystifying-pools-groups-and-limits
        group = str(pools)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()
        pool = project_name

        messager("Getting scene\nprogress:10")
        try:
            valid_version = scene_object.get_valid_versions()[1]  # first is HEAD
        except IndexError:
            logger.error("Cannot send this scene in Deadline, there is no VALID versions !")
            return []

        scene_path = str(scene_object.get_version_path(version=valid_version, in_repo=True))
        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]

        # Blender render options are limited so we defined env variables which will be handled
        # by smks_studio.flow.burrow.work_files.blender.lighting.LightingContext
        jobs = []
        global_job_env = environment.get_env(scene_object.get_context_node(), for_rendering=True)
        global_job_env['SMKS_BLENDER_RENDER_FORMAT'] = str(format)
        global_job_env['SMKS_BLENDER_RENDER_WIDTH'] = str(image_width)
        global_job_env['SMKS_BLENDER_RENDER_HEIGHT'] = str(image_height)
        global_job_env['SMKS_BLENDER_RENDER_FPS'] = str(fps)
        global_job_env['SMKS_BLENDER_RENDER_ENGINE'] = engine
        global_job_env['SMKS_BLENDER_RENDER_CAM'] = cam_name
        global_job_env['SMKS_BLENDER_RENDER_SETTINGS_OVERRIDE'] = json.dumps(settings_override)
        global_job_env['SMKS_BLENDER_USE_SCENE_SETTINGS'] = str(use_scene_settings)
        global_job_env['SMKS_BLENDER_RENDER_METADATA'] = "Version : {}".format(valid_version)

        if not layers:
            layers = ['']

        job_group = ""
        if job_folder_path:
            job_path = job_folder_path
        else:
            job_path = ["{} {}".format(project_name, dept)]

        kabaret_args = json.dumps(self.root().session().cmds.Cluster.get_connection_info())

        for layer in layers:
            messager("Configure Job for %s %s\nprogress:%r" % (cam_name, layer, 20))

            output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                scene_basename, layer, True
            )
            render_basename = os.path.basename(output_folder.path()) + ".####"

            destination_folder, layer_version = self.get_versioned_path(output_folder, version)

            job_name = "{}{}{}".format(
                job_name_prefix,
                self.compute_job_name('', scene_path, layer_version, '', layer, valid_version),
                job_name_suffix
            )

            # flag work file to specify with which render version it's linked
            vs_system.add_version_to_version(scene_object, "RENDER_{}_{}".format(layer, layer_version),
                                             vs_system.get_valid_version())

            job_env = global_job_env.copy()
            job_env['SMKS_BLENDER_RENDER_LAYER'] = str(layer)

            job = self.make_job_files(
                "SmksBlender", job_name, scene_path, destination_folder, output_folder.oid(),
                frames, pool, group, job_path, dept, priority, packet_size, job_env, dict(
                    SceneFile=scene_path,
                    OutputFilename=render_basename,
                    KabaretClusterArgs=kabaret_args,
                    EnvOID=environment.oid() if environment else ''
                ),
               job_start_callback_oid, job_end_callback_oid, paused
            )
            jobs.append(job)

        messager("Submitting jobs\nprogress:%r" % 70)
        self.ensure_pool_exists(pool)
        jobs_id = submit_jobs(self.client_path.get(), jobs)

        messager("Submitted\nprogress:100")
        return jobs_id

    def get_maya_plugin_path(self):
        return os.path.join(
            self.repository_path.get(), "submission", "Maya", "Client"
        )

    def submit_renderman_render_job(
            self, dept,
            scene_object, render_folders, render_basename, version, engine, cam_name,
            frames, fps, image_width, image_height, format, use_scene_settings, settings_override,
            environment, layers=None, pools='SUPA_ALL', priority=1,
            packet_size=5, paused=True, job_folder_path=None, job_name_prefix='', job_name_suffix='',
            job_start_callback_oid="", job_end_callback_oid=""
    ):
        from .deadline_command import submit_jobs
        import json

        if job_folder_path is None:
            job_folder_path = []

        logger = logging.getLogger('kabaret.smks_studio.dispatcher')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Dispatcher are not unicode compatible :/
        dept = str(dept)
        cam_name = str(cam_name)
        format = str(format)
        group = str(pools)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()
        pool = project_name

        messager("Getting scene\nprogress:10")

        # Directly read the rib folder without versioning
        scene_path = scene_object.get_direct_write_path()
        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]

        jobs = []
        global_job_env = environment.get_env(scene_object.get_context_node(), for_rendering=True)

        if not layers:
            layers = ['defaultRenderLayer']

        job_group = ""
        if job_folder_path:
            job_path = job_folder_path
        else:
            job_path = ["{} {}".format(project_name, dept)]

        kabaret_args = json.dumps(self.root().session().cmds.Cluster.get_connection_info())

        for layer in layers:
            messager("Configure Job for %s %s\nprogress:%r" % (cam_name, layer, 20))

            output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                scene_basename, layer, True
            )
            render_basename = os.path.basename(output_folder.path())

            destination_folder, layer_version = self.get_versioned_path(output_folder, version)

            job_name = "{}{}{}".format(
                job_name_prefix,
                self.compute_job_name('', scene_path, layer_version, '', layer),
                job_name_suffix
            )

            # flag work file to specify with which render version it's linked
            vs_system.add_version_to_version(scene_object, "RENDER_{}_{}".format(layer, layer_version),
                                             vs_system.get_valid_version())

            job_env = global_job_env.copy()

            job = self.make_job_files(
                "SmksRenderMan", job_name, scene_path, destination_folder, output_folder.oid(),
                frames, pool, group, job_path, dept, priority, packet_size, job_env, dict(
                    RibFolder=scene_path,
                    OutputFilename=render_basename,
                    OutputFormat=format,
                    KabaretClusterArgs=kabaret_args,
                    EnvOID=environment.oid() if environment else ''
                ),
               job_start_callback_oid, job_end_callback_oid, paused
            )
            jobs.append(job)

        messager("Submitting jobs\nprogress:%r" % 70)
        self.ensure_pool_exists(pool)
        jobs_id = submit_jobs(self.client_path.get(), jobs)

        messager("Submitted\nprogress:100")
        return jobs_id

    def submit_nuke_job(
        self, template_id,
        dept, project_tools_path,
        script_object, render_folders, version, render_node_names,
        first, last, step, image_extension,
        environment, width, height, override_job_error_limit, job_error_limit, color_space="",
        pools='SUPA_ALL', priority=1, packet_size=5, paused=True, all_in_one=False,
        job_folder_path=None, job_name_prefix="", job_name_suffix="",
        job_start_callback_oid="", job_end_callback_oid=""
    ):
        from .deadline_command import submit_jobs
        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config

        logger = logging.getLogger('kabaret.smks_studio.dispatcher')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()

        # Muster API is no unicode compatible :/
        dept = str(dept)
        # in deadline, we manage "pool" as "group"
        # and pool is used to separate projects
        # see https://www.awsthinkbox.com/tutorial/demystifying-pools-groups-and-limits
        group = str(pools)
        pool = project_name

        messager("Getting scene\nprogress:10")
        try:
            valid_version = script_object.get_valid_versions()[1]  # first is HEAD
        except IndexError:
            logger.error("Cannot send this scene in Deadline, there is no VALID versions !")
            return []

        scene_path = str(script_object.get_version_path(version=valid_version, in_repo=True))
        script_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]

        # Nuke options are limited so we defined env variables which will be handled
        # by smks_studio.flow.common.dcc_scripts.nuke.py_render.prepare_write_node
        jobs = []
        global_job_env = dict()
        global_job_env['SMKS_RENDER_OUT_WIDTH'] = str(width)
        global_job_env['SMKS_RENDER_OUT_HEIGHT'] = str(height)
        global_job_env['SMKS_RENDER_OUT_CONFIG_NAME'] = image_extension
        global_job_env['SMKS_NUKE_RENDER_OUT_COLOR_SPACE'] = color_space

        frames = self.format_frames_value_from_range(first, last, step)

        if job_folder_path:
            job_path = job_folder_path
        else:
            job_path = ["{} {}".format(self.root().project().name(), dept)]
        kabaret_args = json.dumps(self.root().session().cmds.Cluster.get_connection_info())
        i = 0
        render_count = len(render_node_names)
        render_images = dict()
        scene_version_entry = script_object.get_version_entry(
            valid_version
        )

        for render_node_name in render_node_names:
            progress = render_node_name, 20 + i * 50 / render_count
            messager("Configure Job for %r\nprogress:%r" % progress)

            output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                script_basename, render_node_name, True
            )
            img_basename = os.path.basename(output_folder.path())

            # Dirty solution to shorten the path name (otherwise it exceeds the 260characters limits)
            basename_first_part = '_'.join(img_basename.split('_')[:2])
            basename_second_part = '_'.join(img_basename.split('_')[3:])
            shortened_img_basename = '_'.join([basename_first_part, basename_second_part])
            img_basename = shortened_img_basename

            comment = "Render of {}.{}\n{}".format(
                script_object.path_basename(), valid_version, scene_version_entry[3]
            )
            destination_folder, layer_version = self.get_versioned_path(
                output_folder, version,
                message=comment
            )

            helper_file = os.path.join(destination_folder, ".Comment")
            with open(helper_file, 'w') as fp:
                fp.write(comment)

            # flag work file to specify with which render version it's linked
            # vs_system.add_version_to_version(script_object,
            #                                  "RENDER_{}_{}".format(render_node_name, layer_version),
            #                                  vs_system.get_valid_version())

            image_name = os.path.join(destination_folder, img_basename) + '.%04d'
            if image_extension:
                image_name += '.' + out_config.get_config_extension(image_extension)
            render_images[render_node_name] = dict(
                path=image_name,
                version=layer_version,
                oid=output_folder.oid()
            )
            i += 1

        messager("Configure Jobs\nprogress:80")
        if all_in_one:
            messager("Configure Job All in one\nprogress:80")
            job_env = global_job_env.copy()
            job_name = self.compute_job_name(
                project_name, script_basename, version, '', 'ALL-IN-ONE', scene_version=valid_version
            )
            destination_folder = render_folders.path()

            output_folder_oid = ""
            for render_node_name, image_info in render_images.items():
                render_env_var = 'SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)
                job_env[render_env_var] = image_info["path"].replace('=', self.EQ_TOKEN)
                output_folder_oid = image_info["oid"]

            job = self.make_job_files(
                "SmksNuke", job_name, scene_path, destination_folder, output_folder_oid, frames,
                pool, group, job_path, dept, priority, packet_size, job_env, dict(
                    SceneFile=scene_path,
                    KabaretClusterArgs=kabaret_args,
                    EnvOID=environment.oid() if environment else ''
                ),
                job_start_callback_oid,
                job_end_callback_oid,
                paused,
                comment=scene_version_entry[3],
                override_job_error_limit=override_job_error_limit,
                job_error_limit=job_error_limit
            )
            jobs.append(job)
        else:
            for render_node_name, image_info in render_images.items():
                messager("Configure Job {}\nprogress:80".format(render_node_name))
                destination_folder = os.path.dirname(image_info["path"])

                job_env = global_job_env.copy()
                render_env_var = 'SMKS_RENDER_OUT_PATH_{}'.format(render_node_name)
                job_env[render_env_var] = image_info["path"].replace('=', self.EQ_TOKEN)

                job_name = self.compute_job_name(
                    project_name, script_basename, image_info["version"], '', render_node_name,
                    scene_version=valid_version
                )

                job_name = "{}{}{}".format(
                    job_name_prefix, job_name, job_name_suffix
                )

                messager("Compute Job file {}\nprogress:80".format(render_node_name))
                job = self.make_job_files(
                    "SmksNuke", job_name, scene_path, destination_folder, image_info["oid"],
                    frames, pool, group, job_path, dept, priority, packet_size, job_env, dict(
                        SceneFile=scene_path,
                        KabaretClusterArgs=kabaret_args,
                        WriteNode=render_node_name,
                        EnvOID=environment.oid() if environment else ''
                    ),
                    job_start_callback_oid,
                    job_end_callback_oid,
                    paused,
                    comment=scene_version_entry[3],
                    override_job_error_limit=override_job_error_limit,
                    job_error_limit=job_error_limit
                )
                jobs.append(job)

        messager("Submitting jobs\nprogress:%r" % 70)
        jobs_id = submit_jobs(self.client_path.get(), jobs)

        messager("Submitted\nprogress:100")
        return jobs_id

    def submit_kabaret_process(self, job_name, dept, function_oid, parameters_dict, environment,
                               pools='SUPA_ALL', priority=1, paused=False, job_folder_path=[],
                               job_start_callback_oid="", job_end_callback_oid=""):
        import smks_studio
        from smks_studio.bash import execute_flow_method
        from .deadline_command import submit_jobs

        logger = logging.getLogger('kabaret.smks_studio.dispatcher')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        # Muster API is no unicode compatible :/
        dept = str(dept)
        group = str(pools)

        project_name = str(self.root().project().name())
        pool = project_name
        kabaret_args = json.dumps(self.root().session().cmds.Cluster.get_connection_info())

        # Set file to execute
        local_repo_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        server_repo_path = os.path.abspath(
            os.path.join(self.root().project().smks_repo_path.get(), "smks_studio_home", "python")
        )

        job_file = execute_flow_method.__file__.replace(".pyc", ".py")
        job_file = job_file.replace(local_repo_path, server_repo_path).replace("\\", "/")

        server_repo_path = os.path.join(
            os.path.abspath(self.root().project().smks_repo_path.get()),
            "smks_studio_home", "python"
        )

        job_env = environment.copy()
        job_env["PYTHONPATH"] = server_repo_path

        if job_folder_path:
            job_path = job_folder_path
        else:
            job_path = ["{} {}".format(self.root().project().name(), dept)]

        function_params = json.dumps(parameters_dict)

        job_files = self.make_job_files(
            "SmksPython", job_name, job_file, "", "",
            "", pool, group, job_path, dept, priority, 1, job_env, dict(
                ScriptFile=job_file,
                Arguments="\"{}\" \"{}\"".format(function_oid, function_params.replace('"', '\\"')),
                Version=sys.version[:3],
                KabaretClusterArgs=kabaret_args,
            ),
           job_start_callback_oid, job_end_callback_oid, paused
        )
        jobs_id = submit_jobs(self.client_path.get(), [job_files])

        return jobs_id

    def get_job_status(self, job_id):
        from smks_studio.flow.common.dispatcher.deadline import deadline_command
        script = os.path.join(os.path.dirname(__file__), "get_job_status.py")
        return_code, out = deadline_command.execute_script(self.client_path.get(), script, [job_id])

        if "ERROR:" in out.rsplit('\n', 1)[-1]:
            return self.RENDER_STATUS.ERROR, out
        return self.RENDER_STATUS.TO_CHECK, out.split("OUTPUT:", 1)[-1]

    def get_job_info(self, job_id):
        from smks_studio.flow.common.dispatcher.deadline.deadline_command import (
            get_job_attribute, get_jobs_names, get_job_key_value
        )

        job = dict()
        job["name"] = get_jobs_names(self.client_path.get(), [job_id])[0]
        try:
            job["output_folder"] = get_job_attribute(self.client_path.get(), job_id, "OutputDirectory")
        except subprocess.CalledProcessError:
            output_filename = get_job_attribute(self.client_path.get(), job_id,
                                                "OutputFilename")
            job["output_folder"] = os.path.dirname(output_filename)
        job["output_folder_oid"] = get_job_key_value(self.client_path.get(), job_id, "smks_folder_oid")

        return job

    def submit_maya_render_job(
        self, renderer, dept, scene_object, render_folders, render_basename, version,
        cam_name, layers, frames, frame_rate, image_width, image_height,
        file_format, environment, pools, priority, packet_size, paused, override_job_error_limit, job_error_limit,
        job_folder_path=None, job_name_prefix="", job_name_suffix="",
        inherit_previous_render=False, job_start_callback_oid="", job_end_callback_oid=""
    ):
        from .deadline_command import submit_jobs
        import json

        if job_folder_path is None:
            job_folder_path = []

        logger = logging.getLogger('kabaret.smks_studio.dispatcher')
        messager = lambda x: logger.info(x) if 'progress:' in x else logger.debug(x)

        project_name = str(self.root().project().name())
        vs_system = self.root().project().versioning_system()
        group = pools
        pool = project_name

        messager("Getting scene\nprogress:10")

        valid_versions = [
            v for v in scene_object.get_valid_versions() if v != "HEAD"
        ]
        try:
            valid_version = valid_versions[0]
        except IndexError:
            logger.error("Cannot send this scene in Deadline, there is no VALID versions !")
            return []

        scene_path = str(scene_object.get_version_path(version=valid_version, in_repo=True))
        scene_basename = os.path.split(scene_path)[-1].split('.', 1)[0].split('=', 1)[-1]

        jobs = []
        global_job_env = environment.get_env(scene_object.get_context_node(), for_rendering=True)

        if not layers:
            layers = ['defaultRenderLayer']

        if job_folder_path:
            job_path = job_folder_path
        else:
            job_path = [project_name, dept]

        kabaret_args = json.dumps(self.root().session().cmds.Cluster.get_connection_info())
        scene_version_entry = scene_object.get_version_entry(
            valid_version
        )

        if "deep" in file_format.lower():
            file_format = "deepexr"  # compatibility arnold
        if "exr" in file_format.lower():
            file_format = "exr"  # compatibility arnold

        for layer in layers:
            messager("Configure Job for %s %s\nprogress:%r" % (cam_name, layer, 20))
            layer_name = layer.replace("rs_", "").replace(" ", "_")

            output_folder = render_folders.get_folder_from_scene_name_and_render_name(
                scene_basename, layer_name, True
            )
            render_basename = os.path.basename(output_folder.path())
            render_basename = render_basename.replace(layer_name, "<RenderLayer>")  # trick to avoid sub_folder

            # Dirty solution to shorten the path name (otherwise it exceeds the 260characters limits)
            basename_first_part = '_'.join(render_basename.split('_')[:2])
            basename_second_part = '_'.join(render_basename.split('_')[3:])
            shortened_render_basename = '_'.join([basename_first_part, basename_second_part])
            render_basename = shortened_render_basename

            comment = "Render of {}.{}\n{}".format(
                scene_object.path_basename(), valid_version, scene_version_entry[3]
            )
            destination_folder, layer_version = self.get_versioned_path(
                output_folder, "Render_of_{}".format(valid_version),
                message=comment
            )

            if inherit_previous_render:
                previous_folder, previous_version = self.get_previous_version_path(output_folder, version)
                threading.Thread(
                    target=copy_folder,
                    args=(previous_folder, destination_folder),
                    kwargs=dict(logger=logging.getLogger("kabaret.smks_studio.files").info)
                ).start()
                time.sleep(2)

            helper_file = os.path.join(destination_folder, ".Comment")
            with open(helper_file, 'w') as fp:
                fp.write(comment)

            job_name = self.compute_job_name(
                '', scene_path, layer_version, '', layer_name, scene_version=valid_version
            )
            job_name = "{}{}{}".format(
                job_name_prefix,
                job_name,
                job_name_suffix
            )

            # flag work file to specify with which render version it's linked
            # vs_system.add_version_to_version(
            #     scene_object, "RENDER_{}_{}".format(layer_name, layer_version),
            #     vs_system.get_valid_version()
            # )

            job_env = global_job_env.copy()

            job = self.make_job_files(
                "SmksMayaRender", job_name, scene_path, destination_folder, output_folder.oid(),
                frames, pool, group, job_path, dept, priority, packet_size, job_env, dict(
                    SceneFile=scene_path,
                    Renderer=renderer,
                    Camera=cam_name,
                    RenderLayer=layer,
                    ImageWidth=image_width,
                    ImageHeight=image_height,
                    OutputFilePath=destination_folder,
                    OutputFilename=render_basename,
                    FileFormat=file_format,
                    KabaretClusterArgs=kabaret_args,
                    EnvOID=environment.oid() if environment else ''
                ),
                job_start_callback_oid, job_end_callback_oid, paused,
                comment=scene_version_entry[3],
                override_job_error_limit=override_job_error_limit,
                job_error_limit=job_error_limit
            )
            jobs.append(job)

        messager("Submitting jobs\nprogress:%r" % 70)
        self.ensure_pool_exists(pool)
        jobs_id = submit_jobs(self.client_path.get(), jobs)

        messager("Submitted\nprogress:100")
        return jobs_id


class DeadlineWorkerSession(KabaretSession):

    """
    Used by the DeadlinePlugins in the GlobalJobPreload.py script
    """
    def __init__(self, plugin):

        super(DeadlineWorkerSession, self).__init__('KabaretDeadline')
        cluster_args = ["BDD_redis.supamonks.lan", "6379", "SMKS", "0", "", "Lividly=Shimmy9=Skincare"]

        self.cmds.Cluster.smksconnect(*cluster_args)
        self.env_oid = ""
        self.env = None

    def _create_actors(self):
        super()._create_actors()
        SmksFlow(self)
        ClusterWithCredentials(self)

    def _on_cluster_connected(self):
        self.get_actor('Flow').on_session_connected()

    def get_env(self, plugin):
        self.env_oid = plugin.GetPluginInfoEntryWithDefault("EnvOID", "") \
                       or "/QUIC/environments/environments/Maya/environments/Lighting"
        env = self.get_actor('Flow').get_object(self.env_oid)
        return env

    def get_executable(self, plugin):
        # execute the script
        self.env_oid = plugin.GetPluginInfoEntryWithDefault("EnvOID", "") \
                       or "/QUIC/environments/environments/Maya/environments/Lighting"
        self.env = self.get_actor('Flow').get_object(self.env_oid)

        try:
            executable = self.env.get_editor()
            return executable
        except Exception as err:
            import time
            import traceback

            plugin.LogInfo('----------- CLIENT ACTION ERROR TRACE --------------')
            traceback.print_exc()
            plugin.LogInfo('----------------------------------------------------')
            plugin.LogInfo('logging error in client action: %s' % err)
        return None