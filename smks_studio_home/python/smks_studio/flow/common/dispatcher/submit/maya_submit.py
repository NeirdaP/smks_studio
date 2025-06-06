import logging

from kabaret import flow

from ..jobs import RenderJobs
from . import (
    DispatcherSubmitGroup, SubmitRenderAction, DispatcherSettingsGroup, \
    SubmitVersion, ImageSettingsGroup, SequenceSettingsGroup,
    RenderJobSettingsGroup, FileFormatValue, SettingValue, SettingChoiceValue
)


class CameraValue(SettingChoiceValue):
    """
    Check the maya_camera_names param of the task to list the available cameras
    """

    def choices(self):
        cameras = self.get_dispatcher_group().get_maya_camera_names()
        if cameras:
            if not isinstance(cameras, list):
                cameras = [cameras]
            return [""] + cameras
        return [""]

    def get_default_value(self):
        choices = self.choices()
        if len(choices) > 1:
            return choices[1]
        return ""


class RenderLayersChoices(flow.values.MultiChoiceValue):
    """
    check the maya_render_layers param of the task to list the available render
    layers
    """
    _parent = flow.Parent()

    DEFAULT_EDITOR = "smks_multichoice"
    STRICT_CHOICES = False

    def __init__(self, parent, name):
        super(RenderLayersChoices, self).__init__(parent, name)
        self.render_layers = dict()

    def get_dispatcher_group(self):
        return self._parent.get_dispatcher_group()

    def reset_choices(self):
        try:
            self.render_layers = self.get_dispatcher_group().get_maya_render_layers()
        except AttributeError as e:
            logging.getLogger("kabaret.smks_studio.submit").warning(
                "Cannot find render layers: {}".format(e)
            )

    def choices(self):
        self.reset_choices()
        choices = list(self.render_layers.keys())
        if self.render_layers and not self.get():
            self.set(choices)
        return choices
    
    def get(self):
        return super(RenderLayersChoices, self).get() or []

    def resolved(self):
        if not self.render_layers:
            self.reset_choices()
        return [self.render_layers.get(layer, "") for layer in self.get()]


class RenderSettingsGroup(DispatcherSettingsGroup):
    _main_settings = flow.Parent()

    camera = flow.Param('', CameraValue)
    render_layers = flow.Param([], RenderLayersChoices)
    file_format = flow.Param('', FileFormatValue)

    def default_namespace(self):
        return "render"


class SubmitMayaRenderAction(SubmitRenderAction):
    _turn = flow.Parent(2)

    job_settings = flow.Child(RenderJobSettingsGroup)  # type: RenderJobSettingsGroup
    sequence_settings = flow.Child(SequenceSettingsGroup)  # type: SequenceSettingsGroup
    image_settings = flow.Child(ImageSettingsGroup)  # type: ImageSettingsGroup
    render_settings = flow.Child(RenderSettingsGroup).ui(expanded=True)  # type: RenderSettingsGroup


class MayaRenderSubmitGroup(DispatcherSubmitGroup):
    """
    Submit group for maya rendering. The render engine is define in
    smks_studio.flow.burrow.project.settings.Settings.
    """
    _task = flow.Parent(3)
    _turn = flow.Parent()

    jobs = flow.Child(RenderJobs)
    submit = flow.Child(SubmitMayaRenderAction).ui(hidden=True)  # type: SubmitMayaRenderAction

    def get_dispatcher_group(self):
        return self

    def get_maya_render_layers(self):
        return self.get_task().maya_render_layers.get()

    def get_maya_camera_names(self):
        return self.get_task().maya_camera_names.get()

    def get_settings(self):
        return self.submit

    def get_entity_settings(self):
        return self.get_entity().get_settings()

    def get_image_settings(self):
        return self.get_entity().get_settings().image

    def get_entity(self):
        return self.get_task().get_entity()

    def _submit_job(
            self, dispatcher, project_name, project_tools_path, dept, scene_object,
            render_folders, settings_dict, environment,
            job_start_callback_oid, job_end_callback_oid, job_folder_path=None
    ):
        version = settings_dict['version']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        custom_frames = settings_dict['sequence.custom_frames']
        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']
        frame_rate = settings_dict['image.frame_rate']
        pool = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']
        override_job_error_limit = settings_dict['job.override_error_limit']
        job_error_limit = settings_dict['job.error_limit']

        camera = settings_dict['render.camera']
        layers = settings_dict['render.render_layers']
        file_format = settings_dict['render.file_format']

        inherit_previous_render = settings_dict.get("inherit_previous_render", False)

        render_basename = render_folders.path_basename() + ".####"
        submit_check_frame = settings_dict.get("job.check_frames_job", False)

        jobs_ids = []

        if not custom_frames:
            frames = dispatcher.format_frames_value_from_range(first, last, step)
        else:
            frames = custom_frames

        job_prefix = self.get_job_prefix()

        maya_engine = self.root().project().settings.rendering.maya_engine.get()

        if submit_check_frame:
            first += 1
            last -= 1

        jobs_ids += dispatcher.submit_maya_render_job(
            maya_engine, dept, scene_object,
            render_folders, render_basename, version,
            camera, layers, frames, frame_rate, image_width, image_height,
            file_format, environment, pool,
            priority, packet_size, paused, override_job_error_limit, job_error_limit,
            job_folder_path=job_folder_path,
            job_name_prefix=job_prefix,
            inherit_previous_render=inherit_previous_render,
            job_start_callback_oid=job_start_callback_oid,
            job_end_callback_oid=job_end_callback_oid
        )

        if submit_check_frame:
            first -= 1
            last += 1

            frames = dispatcher.format_frames_value_from_list(
                (int(first), int((int(last) + int(first)) / 2), int(last)))

            jobs_ids += dispatcher.submit_maya_render_job(
                maya_engine, dept, scene_object,
                render_folders, render_basename,
                self.root().project().versioning_system().get_hero_version(),
                camera, layers, frames, frame_rate,
                image_width, image_height, file_format,
                environment, pools=pool, priority=85,
                packet_size=1, paused=False,
                job_folder_path=job_folder_path,
                job_name_prefix=job_prefix,
                job_name_suffix=' CHECK FRAMES',
                job_start_callback_oid=job_start_callback_oid,
                job_end_callback_oid=job_end_callback_oid,
                job_error_limit=job_error_limit,
                override_job_error_limit=override_job_error_limit
            )

        return jobs_ids
