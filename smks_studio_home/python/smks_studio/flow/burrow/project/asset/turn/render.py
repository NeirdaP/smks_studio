from kabaret import flow

from smks_studio.flow.burrow.work_files.blender.dispatcher import LookdevSequenceSettingsGroup, LayerChoices
from smks_studio.flow.common.dispatcher.render_jobs import RenderJobs
from smks_studio.flow.common.dispatcher.submit import DispatcherSubmitGroup, SubmitAction, DispatcherSettingsGroup, \
    SubmitVersion
from smks_studio.flow.common.dispatcher.submit import ImageSettingsGroup
from smks_studio.flow.common.dispatcher.submit import JobSettingsGroup


class TurnRenderSettingsGroup(DispatcherSettingsGroup):
    _main_settings = flow.Parent()


class BlenderTurnRenderSettingsGroup(TurnRenderSettingsGroup):
    layers = flow.Param(LayerChoices.get_default(), LayerChoices)
    use_simplify = flow.BoolParam(False) \
        .ui(tooltip="Enable/Disable Blender \"simplify\" option before rendering")

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            use_simplify=self.use_simplify.get(),
            layers=self.layers.get(),
            format="EXR",
        ))


class MayaTurnRenderSettingsGroup(TurnRenderSettingsGroup):
    pass


class SubmitTurnAction(SubmitAction):
    _turn = flow.Parent(2)

    render_settings = flow.Child(TurnRenderSettingsGroup)
    job_settings = flow.Child(JobSettingsGroup)  # type: JobSettingsGroup
    sequence_settings = flow.Child(LookdevSequenceSettingsGroup)
    image_settings = flow.Child(ImageSettingsGroup)

    version = flow.Param(SubmitVersion.get_default_value(),
                         SubmitVersion)

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings.update(self.sequence_settings.as_dict('sequence'))
        settings.update(self.image_settings.as_dict('image'))
        settings.update(self.render_settings.as_dict('render'))
        settings['version'] = self.version.resolved()
        settings['use_scene_settings'] = True
        return settings


class BlenderSubmitTurnAction(SubmitAction):
    render_settings = flow.Child(BlenderTurnRenderSettingsGroup)

    def get_blender_scene(self):
        return self._turn.turn_scene


class MayaSubmitTurnAction(SubmitTurnAction):
    render_settings = flow.Child(MayaTurnRenderSettingsGroup)


class BlenderTurnSubmitGroup(DispatcherSubmitGroup):
    _asset = flow.Parent(3)
    _turn = flow.Parent()  # type: AssetTurn

    jobs = flow.Child(RenderJobs)
    submit = flow.Child(BlenderSubmitTurnAction)

    def get_dispatcher_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_image_settings(self):
        return self.submit.image_settings

    def get_montage(self):
        return None

    def get_shot_settings(self):
        return self._asset.get_settings()

    def get_render_file_object(self):
        return self._turn.turn_scene.file  # .get_direct_read_path()

    def get_render_folders(self):
        return self._turn

    def get_dept(self):
        return "Turn"

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.blender_edit.get_environment()

    def _submit_job(self, dispatcher, project_name, project_tools_path, dept, scene_object,
                    vrak_object, render_folders, project_path, settings_dict, environment,
                    inherit_previous_render, job_start_callback_oid, job_end_callback_oid):
        version = settings_dict['version']
        use_scene_settings = settings_dict['use_scene_settings']

        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        custom_frames = settings_dict['sequence.custom_frames']

        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']

        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        use_simplify = settings_dict['render.use_simplify']
        layers = settings_dict['render.layers']
        frame_rate = settings_dict['image.frame_rate']
        format = settings_dict['render.format']

        render_basename = render_folders.path_basename() + ".####"

        jobs_ids = []

        settings_override = {"render_use_simplify": use_simplify}

        if not custom_frames:
            frames = dispatcher.format_frames_value_from_range(first, last, step)
        else:
            frames = custom_frames

        job_prefix = self.get_job_prefix()

        job_id = dispatcher.submit_blender_render_job(
            dept, scene_object,
            render_folders, render_basename, version,
            "", "", frames, frame_rate, image_width,
            image_height, format, use_scene_settings,
            settings_override, environment,
            layers=layers, pools=pools,
            priority=priority, packet_size=packet_size,
            paused=paused, job_name_prefix=job_prefix,
            job_start_callback_oid=job_start_callback_oid,
            job_end_callback_oid=job_end_callback_oid
        )

        jobs_ids += job_id

        """if self.submit.job_settings.check_frames_job.get():
            project_name = str(self.root().project().name())
            job_folder_path = ['__Priority', project_name]

            frames = dispatcher.format_frames_value_from_list(
                (int(first), int((int(last) + int(first)) / 2), int(last)))

            jobs_ids += dispatcher.submit_blender_render_job(
                template_id, dept, scene_object,
                render_folders, render_basename,
                "HEAD", "", "", frames, frame_rate,
                image_width, image_height, format,
                use_scene_settings, settings_override,
                environment, layers=layers,
                pools='GPU', priority=10,
                packet_size=1, paused=False,
                job_folder_path=job_folder_path,
                job_name_prefix=job_prefix,
                job_name_suffix=' CHECK FRAMES',
                job_start_callback_oid=job_start_callback_oid,
                job_end_callback_oid=job_end_callback_oid
            )
            # do not rerender these frames
            first += 1
            last -= 1"""

        return jobs_ids


class MayaTurnSubmitGroup(DispatcherSubmitGroup):
    _asset = flow.Parent(3)
    _turn = flow.Parent()  # type: AssetTurn

    jobs = flow.Child(RenderJobs)

    submit = flow.Child(MayaSubmitTurnAction)

    def get_dispatcher_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_image_settings(self):
        return self.submit.image_settings

    def get_montage(self):
        return None

    def get_shot_settings(self):
        return self._asset.get_settings()

    def get_render_file_object(self):
        return self._turn.turn_scene.file  # .get_direct_read_path()

    def get_render_folders(self):
        return self._turn

    def get_dept(self):
        return "Turn"

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.maya_edit.get_environment()

    def _submit_job(self, dispatcher, project_name, project_tools_path, dept, scene_object,
                    vrak_object, render_folders, project_path, settings_dict, environment,
                    inherit_previous_render, job_start_callback_oid, job_end_callback_oid):
        version = settings_dict['version']
        use_scene_settings = settings_dict['use_scene_settings']

        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        custom_frames = settings_dict['sequence.custom_frames']

        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']

        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        use_simplify = settings_dict['render.use_simplify']
        layers = settings_dict['render.layers']
        frame_rate = settings_dict['image.frame_rate']
        format = settings_dict['render.format']

        render_basename = render_folders.path_basename() + ".####"

        jobs_ids = []

        settings_override = {"render_use_simplify": use_simplify}

        if not custom_frames:
            frames = dispatcher.format_frames_value_from_range(first, last, step)
        else:
            frames = custom_frames

        job_prefix = self.get_job_prefix()

        job_id = dispatcher.submit_maya_render_job(
            dept, scene_object,
            render_folders, render_basename, version,
            "", "", frames, frame_rate, image_width,
            image_height, format, use_scene_settings,
            settings_override, environment,
            layers=layers, pools=pools,
            priority=priority, packet_size=packet_size,
            paused=paused, job_name_prefix=job_prefix,
            job_start_callback_oid=job_start_callback_oid,
            job_end_callback_oid=job_end_callback_oid
        )

        jobs_ids += job_id

        """if self.submit.job_settings.check_frames_job.get():
            project_name = str(self.root().project().name())
            job_folder_path = ['__Priority', project_name]

            frames = dispatcher.format_frames_value_from_list(
                (int(first), int((int(last) + int(first)) / 2), int(last)))

            jobs_ids += dispatcher.submit_blender_render_job(
                template_id, dept, scene_object,
                render_folders, render_basename,
                "HEAD", "", "", frames, frame_rate,
                image_width, image_height, format,
                use_scene_settings, settings_override,
                environment, layers=layers,
                pools='GPU', priority=10,
                packet_size=1, paused=False,
                job_folder_path=job_folder_path,
                job_name_prefix=job_prefix,
                job_name_suffix=' CHECK FRAMES',
                job_start_callback_oid=job_start_callback_oid,
                job_end_callback_oid=job_end_callback_oid
            )
            # do not rerender these frames
            first += 1
            last -= 1"""

        return jobs_ids
