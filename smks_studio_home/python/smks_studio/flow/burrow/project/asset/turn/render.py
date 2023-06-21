from kabaret import flow

from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.burrow.work_files.blender.dispatcher import LayerChoices
from smks_studio.flow.common.dispatcher.jobs import RenderJobs
from smks_studio.flow.common.dispatcher.submit import (
    DispatcherSubmitGroup, SubmitAction, DispatcherSettingsGroup, SubmitVersion
)
from smks_studio.flow.common.dispatcher.submit import ImageSettingsGroup
from smks_studio.flow.common.dispatcher.submit import JobSettingsGroup
from smks_studio.flow.common.dispatcher.submit import MontageValue
from smks_studio.flow.common.dispatcher.submit import SequenceSettingsGroup


class TurnRenderSettingsGroup(DispatcherSettingsGroup):
    _main_settings = flow.Parent()

    def default_namespace(self):
        return "render"


class BlenderTurnRenderSettingsGroup(TurnRenderSettingsGroup):
    layers = flow.Param(LayerChoices.get_default(), LayerChoices)
    use_simplify = flow.BoolParam(False) \
        .ui(tooltip="Enable/Disable Blender \"simplify\" option before rendering")
    format = flow.Param("EXR")


class TurnStepFrameValue(MontageValue):
    _parent = flow.Parent()
    _turn = flow.Parent(4)  # type: AssetTurn

    def __init__(self, parent, name):
        super(TurnStepFrameValue, self).__init__(parent, name)
        from smks_studio.flow.burrow.project.asset import Asset
        self._asset = find_closest_parent_of_type(self, Asset)
        print(self.get())

    def compute_frame_step_from_asset_role(self):
        try:
            render_set = self._turn.render_set.get()
            duration = render_set.duration.get()
        except AttributeError:
            return 1
        step = int(duration / self._asset.get_turn_frames_count())
        return step

    def get_montage_value(self, montage):
        return self.compute_frame_step_from_asset_role()


class TurnFirstFrameValue(MontageValue):
    _turn = flow.Parent(4)  # type: AssetTurn

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        try:
            render_set = self._turn.render_set.get()
            return int(render_set.first_frame.get())
        except AttributeError as e:
            print(e)
        return 1


class TurnLastFrameValue(MontageValue):
    _turn = flow.Parent(4)  # type: AssetTurn

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        try:
            render_set = self._turn.render_set.get()
            return int(render_set.last_frame.get())
        except AttributeError as e:
            print(e)
        return 100


class TurnSequenceSettingsGroup(SequenceSettingsGroup):
    first = flow.Param("", TurnFirstFrameValue)
    last = flow.Param("", TurnLastFrameValue)
    step = flow.Param("", TurnStepFrameValue).ui(
        tooltip="Default step is determined from the asset role,"
                " you can configure it in the project settings"
    )


class SubmitTurnAction(SubmitAction):
    _turn = flow.Parent(2)

    render_settings = flow.Child(TurnRenderSettingsGroup)
    job_settings = flow.Child(JobSettingsGroup)  # type: JobSettingsGroup
    sequence_settings = flow.Child(TurnSequenceSettingsGroup).ui(expanded=True)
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
    render_settings = flow.Child(TurnRenderSettingsGroup)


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
                    render_folders, settings_dict, environment,
                    job_start_callback_oid, job_end_callback_oid, job_folder_path=None):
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

        return jobs_ids


class MayaTurnSubmitGroup(DispatcherSubmitGroup):
    _task = flow.Parent(3)
    _turn = flow.Parent()

    # Hack
    _asset = _task

    jobs = flow.Child(RenderJobs)

    submit = flow.Child(MayaSubmitTurnAction)

    def __init__(self, parent, name):
        super(MayaTurnSubmitGroup, self).__init__(parent, name)

    def get_dispatcher_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_on_render_start_callback_oid(self):
        # Generate .rib archives on the farm using the PreTask
        # flow.burrow.products.maya.render.RibProduct.force_generate
        return "{}/force_generate".format(self._turn.turn_scene.rib_product.oid())

    # def get_on_render_end_callback_oid(self):
    #    return "{}/run".format(self._turn.render_folder.send_to_prod_tracker.oid())

    def get_image_settings(self):
        return self.submit.image_settings

    def get_montage(self):
        return None

    def get_shot_settings(self):
        return self._task.get_settings()

    def get_render_file_object(self):
        return self._turn.turn_scene.rib_product.file

    def get_render_folders(self):
        return self._turn

    def get_dept(self):
        return "{}_Turn".format(self._task.name().capitalize())

    def get_job_prefix(self):
        return "{}/{}/TURNS/{}".format(
            self.root().project().name(), self._turn.turn_scene._asset.name(), self._turn.name()
        )

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return self._turn.turn_scene.file.maya_edit.get_environment()

    def _submit_job(self, dispatcher, project_name, project_tools_path, dept, scene_object,
                    render_folders, settings_dict, environment,
                    job_start_callback_oid, job_end_callback_oid, job_folder_path=None):
        version = settings_dict['version']
        use_scene_settings = settings_dict['use_scene_settings']

        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']

        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']

        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']

        layers = ["defaultRenderLayer"]
        frame_rate = settings_dict['image.frame_rate']
        format = settings_dict['render.format']

        render_basename = render_folders.path_basename() + ".####"

        jobs_ids = []

        settings_override = {}

        frames = dispatcher.format_frames_value_from_range(first, last, step)

        job_prefix = self.get_job_prefix()

        job_id = dispatcher.submit_renderman_render_job(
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

        return jobs_ids
