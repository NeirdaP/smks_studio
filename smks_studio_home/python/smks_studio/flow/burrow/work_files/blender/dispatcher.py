# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import contextlib
import logging
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.dispatcher import submit as dispatcher_submit
from smks_studio.flow.common.dispatcher.render_jobs import RenderJobs
from smks_studio.utils.flow_utils import ActionMirror


def get_view_layers_in_blender(result_flag=None):
    """
    print Render items id of the vrak stage between result_flag
    :param result_flag:
    """
    import sys
    import json
    import bpy

    print(bpy.data.filepath)
    layers = [layer.name for layer in bpy.data.scenes[0].view_layers]

    if result_flag:
        sys.stdout.write(result_flag)
        sys.stdout.write(json.dumps(layers))
        sys.stdout.write(result_flag)

    return layers


class EngineValue(dispatcher_submit.SettingValue):

    def get_default_value(self):
        return self.root().project().settings.rendering.blender_farm.engine.get()


class FormatValue(dispatcher_submit.SettingValue):

    def _fill_ui(self, ui):
        if not ui.get("placeholder"):
            default = self.get_default_value()
            ui["placeholder"] = "Default: {} (from project settings)".format(default)

    def get_default_value(self):
        return self.root().project().settings.rendering.format.get()


class UpdateLayersList(SmksAction):
    _main_settings = flow.Parent(3)
    _layers = flow.Parent()

    OK = 'Update'

    def get_blender_scene(self):
        return self._main_settings.get_blender_scene()

    def needs_dialog(self):
        stage = self.get_blender_scene()
        return stage is None or not os.path.exists(stage.path())

    def get_buttons(self):
        stage = self.get_blender_scene()
        if stage is None or not os.path.exists(stage.path()):
            self.set_error_message("Cannot find blender scene !")
            return [self.CANCEL]
        return [self.CANCEL, self.OK]

    def _fetch_layers(self):
        from smks_studio.utils.python import get_call_script
        import subprocess
        import json

        scene = self.get_blender_scene()
        scene_path = scene.path()
        logger = logging.getLogger("kabaret.smks_studio.blender")

        RESULT_FLAG = "-- Result --"
        def_script, call_script = get_call_script(get_view_layers_in_blender,
                                                  result_flag=RESULT_FLAG)
        cmd = [
            scene.blender_edit._get_executable(''), scene_path, '--background',
            "--log-level", "-1", "--debug-python", '--python-expr',
            def_script + '\n' + call_script
        ]

        logger.info("Running Blender to get layers...\nprogress:0")
        logger.debug("Running Blender {}".format(cmd))

        try:
            result = subprocess.check_output(cmd)
            if b"Error: " in result:
                error_message = result.split(b'Error:')[-1].decode()
                raise RuntimeError(
                    "Error when fetching layer: {}".format(error_message)
                )
            result = str(result).split(RESULT_FLAG)[-2]
        except (subprocess.CalledProcessError, RuntimeError) as e:
            logger.info("Fetch failed !\nprogress:100")
            logger.error("Fetch failed !\n{}".format(e))
        else:
            layers = json.loads(result)
            self._layers.set_choices(layers)
            self._layers.touch()
            logger.info("Layers fetched !\nprogress:100")

    def run(self, button):
        if button == self.CANCEL:
            return
        import threading

        scene = self.get_blender_scene()
        scene_path = scene.path()

        if not os.path.isfile(scene_path):
            raise RuntimeError("Cannot read {}".format(scene_path))
        try:
            import bpy
            # try this because we could have dependency in dev for autocompletion
            if bpy.app.background is None:
                raise ImportError("Cannot import bpy")
        except ImportError:
            threading.Thread(target=self._fetch_layers).start()
        else:
            layers = get_view_layers_in_blender(scene_path)
            self._layers.set_choices(layers, clean_current_value=True)
            self._layers.touch()


class AddLayerValueAction(flow.Action):
    _layers = flow.Parent()
    node_name = flow.SessionParam('')

    CANCEL = 'Cancel'
    ADD = 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.ADD]

    def run(self, button):
        if button == self.ADD:
            v = self.node_name.get().strip()
            if v:
                self._layers.add_layer(v)
                self._layers.touch()
        return self.get_result()


class ResetLayersAction(flow.Action):
    _layers = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._layers.reset()


class LayerChoices(flow.values.MultiChoiceValue):
    STRICT_CHOICES = False

    _choices_value = flow.Param([])
    update_layers_list = flow.Child(UpdateLayersList)
    add_layer_action = flow.Child(AddLayerValueAction).ui(label="Add Layer")
    reset_action = flow.Child(ResetLayersAction).ui(label="Reset")

    @classmethod
    def get_default(cls):
        return ['All']

    def reset(self):
        self._choices_value.set([])
        self.set(self.get_default())

    def resolved(self):
        return self.get()

    def add_layer(self, new_layer):
        current = self.get()
        if new_layer not in current:
            self._choices_value.set(current + [new_layer])
            self.add(new_layer)

    def set_choices(self, choices, clean_current_value=True):
        self._choices_value.set(choices)
        if clean_current_value:
            new_value = [value for value in self.get() if value in choices]
            self.set(new_value)

    def choices(self):
        return self._choices_value.get()


class RenderSettingsGroup(dispatcher_submit.DispatcherSettingsGroup):
    _main_settings = flow.Parent()

    # cam_name = flow.Param('')
    layers = flow.Param(LayerChoices.get_default(), LayerChoices)
    use_simplify = flow.BoolParam(False) \
        .ui(tooltip="Enable/Disable Blender \"simplify\" option before rendering")
    # engine = flow.Param('', EngineValue)
    format = flow.Param('', FormatValue)

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            # cam_name=self.cam_name.get(),
            layers=self.layers.get(),
            use_simplify=self.use_simplify.get(),
            # engine=self.engine.resolved(),
            format=self.format.resolved(),
        ))

    def get_blender_scene(self):
        return self._main_settings.get_blender_scene()


class SequenceSettingsGroup(dispatcher_submit.DispatcherSettingsGroup):
    """
    Settings for specifying which frame of the images sequence to render
    TODO: rename it into FrameSettingsGroup ?
    """

    ICON = 'sequence'

    first = flow.Param("", dispatcher_submit.FirstFrameValue)
    last = flow.Param("", dispatcher_submit.LastFrameValue)
    step = flow.Param(1, dispatcher_submit.StepFrameValue)
    custom_frames = flow.Param("", dispatcher_submit.CustomFramesValue)

    def parameters(self):
        return dict([
            (self.first.name(), self.first),
            (self.last.name(), self.last),
            (self.step.name(), self.step),
            (self.custom_frames.name(), self.custom_frames),
        ])

    def duration(self):
        return int(self.last.resolved()) - int(self.first.resolved())


class CheckFramesJobValue(dispatcher_submit.SettingValue):

    def get_unset_value(self):
        return self._default_value


class PausedValue(dispatcher_submit.SettingValue):

    def get_unset_value(self):
        return self._default_value


class PacketSizeValue(dispatcher_submit.PacketSizeValue):

    def get_unset_value(self):
        return self._default_value


class JobSettingsGroup(dispatcher_submit.JobSettingsGroup):
    _submit = flow.Parent(1)

    pool = flow.Param(["GPU"], dispatcher_submit.MultiPoolValue)
    packet_size = flow.Param(1, PacketSizeValue)
    paused = flow.Param(False, PausedValue).ui(editor='bool')
    check_frames_job = flow.Param(True, CheckFramesJobValue).ui(editor='bool',
                                                                tooltip='Create an additionnal Muster job with only the first, middle and last frame with a high priority.')

    def __init__(self, parent, name):
        super(JobSettingsGroup, self).__init__(parent, name)
        inputs_map = self._submit.get_work().get_task().inputs
        # Check the number of input
        if len(inputs_map) > self.root().project().settings.rendering.render_ranch_threshold.get():
            self.pool.set_default_value(["GPU"])

    def parameters(self):
        return dict([
            (self.pool.name(), self.pool),
            (self.priority.name(), self.priority),
            (self.packet_size.name(), self.packet_size),
            (self.paused.name(), self.paused),
            (self.check_frames_job.name(), self.check_frames_job)
        ])


class GpuJobSettingsGroup(JobSettingsGroup):
    pool = flow.Param("GPU", dispatcher_submit.PoolValue)


class SubmitBlenderRenderMirror(ActionMirror):
    _work = flow.Parent()
    publish_n_validate = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(SubmitBlenderRenderMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.dispatcher.submit)

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._mirrored.CANCEL:
            return
        try:
            import bpy
            from smks_studio.flow.common.dcc_scripts.blender import utils
            if bpy.app.background is None:
                raise ImportError("Cannot import bpy")
        except ImportError:  # not blender
            pass
        else:
            utils.save_scene()
        vs_system = self.root().project().versioning_system()
        if self.publish_n_validate.get():
            if self._work.file.can_publish()[0]:
                self._work.file.do_publish("Publish before submitting dispatcher", True)
            elif not vs_system.is_validated(self._work.file):
                self._work.file.validate_last_version.run('')

        return super(SubmitBlenderRenderMirror, self).run(button)


class DoPublishValue(flow.values.BoolValue):
    _work = flow.Parent(3)

    def _fill_ui(self, ui):
        vs_system = self.root().project().versioning_system()
        ui["tooltip"] = "Publish and validate {} before submitting".format(
            self._work.file.path_basename())
        if not self._work.file.can_publish()[0] and vs_system.is_validated(self._work.file):
            ui["editable"] = False
            ui["tooltip"] += "\nIt's already published and validated"


class SubmitBlenderRender(dispatcher_submit.SubmitAction):
    """
    Submit a blender render job, the render engine is configured in the scene.
    It is normally CYCLES according to default configuration.
    """

    _work = flow.Parent(2)
    _dispatcher_group = flow.Parent()
    publish_n_validate = flow.BoolParam(True, DoPublishValue).ui(
        tooltip="Publish and validate scene if possible before submit render."
    )

    render_settings = flow.Child(RenderSettingsGroup)
    job_settings = flow.Child(JobSettingsGroup)  # type: JobSettingsGroup
    sequence_settings = flow.Child(SequenceSettingsGroup)
    image_settings = flow.Child(dispatcher_submit.ImageSettingsGroup)

    # TODO: version param is not really used, we should remove it
    version = flow.Param(dispatcher_submit.SubmitVersion.get_default_value(),
                         dispatcher_submit.SubmitVersion)

    use_scene_settings = flow.BoolParam(True).ui(
        tooltip="If checked, the rendering will not use project configuration to modify the "
                "scene."
    )

    def get_blender_scene(self):
        return self._work.file

    def needs_dialog(self):
        return True

    def allow_context(self, context):
        return 'sub_form' not in context

    def reset(self):
        self.job_settings.reset()
        self.sequence_settings.reset()
        self.image_settings.reset()

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings.update(self.sequence_settings.as_dict('sequence'))
        settings.update(self.image_settings.as_dict('image'))
        settings.update(self.render_settings.as_dict('render'))
        settings['version'] = self.version.resolved()
        settings['use_scene_settings'] = self.use_scene_settings.get()
        return settings

    @contextlib.contextmanager
    def configure_draft(self):
        """
        Context which override render settings for configuring a draft render
        for instance, it configure steps to render only 1/10 frames
        The context should restore the configuration before quitting
        """
        current_job = self.job_settings.values()
        current_seq = self.sequence_settings.values()
        self.sequence_settings.step.set(max(int(self.sequence_settings.duration() * 0.1), 1))
        self.job_settings.packet_size.set(1)
        error = None
        try:
            yield
        except Exception as e:
            error = e
        finally:
            self.job_settings.set_dict(current_job)
            self.sequence_settings.set_dict(current_seq)
        if error:
            raise error

    def get_work(self):
        return self._work


class GoToRenderSettingsAction(flow.Action):
    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class BlenderDispatcherGroup(dispatcher_submit.DispatcherSubmitGroup):
    _asset = flow.Parent(5)
    _task = flow.Parent(3)
    _work = flow.Parent()

    jobs = flow.Child(RenderJobs)
    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(SubmitBlenderRender)  # type: SubmitBlenderRender

    def get_dispatcher_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_shot_settings(self):
        return self._asset.get_settings()

    def get_image_settings(self):
        return self._asset.get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'

    def get_render_file_object(self):
        try:
            self._work.file.get_direct_read_path()
        except:
            raise RuntimeError("Cannot find valid version of %s" % self._work.file.path_basename())
        return self._work.file

    def get_montage(self):
        return self._work._shot.montage

    def get_render_folders(self):
        """
        :return: task, let's task manage render folders
        """
        return self._task

    def get_dept(self):
        return None

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.blender_edit.get_environment()

    def get_project_path(self):
        return ''

    def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._task.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._task.oid())

    def get_job_prefix(self):
        return "{}_{}/".format(
            self.root().project().name(), self._asset._film.name()
        )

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

        # cam_name = settings_dict['render.cam_name']
        # engine = settings_dict['render.engine']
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

        jobs_ids += dispatcher.submit_blender_render_job(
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

        if self.submit.job_settings.check_frames_job.get():
            project_name = str(self.root().project().name())
            job_folder_path = ['__Priority', project_name]

            frames = dispatcher.format_frames_value_from_list(
                (int(first), int((int(last) + int(first)) / 2), int(last)))

            jobs_ids += dispatcher.submit_blender_render_job(
                dept, scene_object,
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
            last -= 1

        return jobs_ids


class LookdevRenderSettings:
    TURN_FRAMES = 100
    TURN_FRAMES_CHAR = 126


class LookdevFirstFrameValue(dispatcher_submit.MontageValue):
    _work = flow.Parent(3)

    def _fill_ui(self, ui):
        ui["placeholder"] = "1 (default)"

    def get_montage(self):
        return None

    def get_unset_value(self):
        return ""

    def get_montage_value(self, montage):
        return 1


class LookdevLastFrameValue(dispatcher_submit.MontageValue):
    _work = flow.Parent(3)

    @property
    def value(self):
        from smks_studio.flow.burrow.project.asset import CharTask
        if isinstance(self._work._asset, CharTask):
            return LookdevRenderSettings.TURN_FRAMES_CHAR
        return LookdevRenderSettings.TURN_FRAMES

    def _fill_ui(self, ui):
        ui["placeholder"] = "{} (default turn duration)".format(self.value)

    def get_montage(self):
        return None

    def get_unset_value(self):
        return ""

    def get_montage_value(self, montage):
        return self.value


class LookdevStepFrameValue(dispatcher_submit.MontageValue):
    _parent = flow.Parent()

    def get_role(self):
        from smks_studio.flow.burrow.project.asset import Asset
        return self._parent.find_closest_parent_of_type(Asset).role.get()

    def get_asset_role_project_setting(self):
        return getattr(self.root().project().settings.asset.roles, self.get_role()).turn_frames

    def compute_frame_step_from_role(self):
        frames = self.get_asset_role_project_setting().get()
        step = int(LookdevRenderSettings.TURN_FRAMES / frames)
        return str(step)

    def _fill_ui(self, ui):
        string = "{} ({})".format(self.compute_frame_step_from_role(), self.get_role())
        project_setting = self.get_asset_role_project_setting()
        if project_setting._default_value != project_setting.get():
            string = "{} (overriden in project settings...)".format(string, project_setting)

        ui["placeholder"] = string

    def get_unset_value(self):
        return ""

    def get_montage_value(self, montage):
        return self.compute_frame_step_from_role()


class LookdevSequenceSettingsGroup(SequenceSettingsGroup):
    first = flow.Param("", LookdevFirstFrameValue)
    last = flow.Param("", LookdevLastFrameValue)
    step = flow.Param("", LookdevStepFrameValue)


class SubmitLoodevRender(SubmitBlenderRender):
    sequence_settings = flow.Child(LookdevSequenceSettingsGroup)


class LookdevDispatcherGroup(BlenderDispatcherGroup):
    """
    TODO: you did shit man, why did you do this ! little scumbag.
    Stop to be a dev
    No you are a bastard, you did not explain why I did shit
    """
    submit = flow.Child(SubmitLoodevRender)

    def get_settings(self):
        return super(LookdevDispatcherGroup, self).get_settings()

    def get_dept(self):
        return 'Lookdev'

    def get_job_prefix(self):
        return "{}_{}/".format(
            self.root().project().name(), self._asset.name()
        )

    def get_montage(self):
        return None


class LookdevContextDispatcherGroup(LookdevDispatcherGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)


class LightingDispatcherGroup(BlenderDispatcherGroup):
    _asset = flow.Parent(5)  # type: smks_studio.flow.burrow.project.shot.Shot

    def get_dept(self):
        return 'Lighting'


class LightingContextDispatcherGroup(LightingDispatcherGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)


class ConfoAnimDispatcherGroup(BlenderDispatcherGroup):
    with flow.group("Settings"):
        job_settings = flow.Child(GpuJobSettingsGroup)

    def get_dept(self):
        return 'Confo_anim'


class ConfoAnimContextDispatcherGroup(ConfoAnimDispatcherGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)
