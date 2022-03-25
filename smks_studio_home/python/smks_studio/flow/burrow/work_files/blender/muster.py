# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
import contextlib

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksRelative
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.muster import submit as muster_submit
from smks_studio.flow.muster.render_jobs import RenderJobs

from smks_studio.flow.common.action.environment import MusterTemplate
from smks_studio.flow.common.action.environment.blender_env import BlenderEnvironment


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


class EngineValue(muster_submit.SettingValue):

    def get_default_value(self):
        return self.root().project().settings.rendering.blender_farm.engine.get()


class FormatValue(muster_submit.SettingValue):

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
        cmd = [scene.blender_edit._get_executable(''), scene_path, '--background', "--log-level", "-1",
               "--debug-python", '--python-expr', def_script + '\n' + call_script]

        logger.info("Running Blender to get layers...\nprogress:0")
        logger.debug("Running Blender {}".format(cmd))

        try:
            result = subprocess.check_output(cmd)
            if b"Error: " in result:
                raise RuntimeError("Error when fetch: {}".format(result.split(b'Error:')[-1].decode()))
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
    update_layers_list = flow.Child(UpdateLayersList)  # type: UpdateLayersList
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


class RenderSettingsGroup(muster_submit.SettingsGroup):

    _main_settings = flow.Parent()

    # cam_name = flow.Param('')
    layers = flow.Param(LayerChoices.get_default(), LayerChoices)
    use_simplify = flow.BoolParam(False)\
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


class SequenceSettingsGroup(muster_submit.SettingsGroup):

    ICON = 'sequence'

    first = flow.Param("", muster_submit.FirstFrameValue)
    last = flow.Param("", muster_submit.LastFrameValue)
    step = flow.Param(1, muster_submit.StepFrameValue)
    custom_frames = flow.Param("", muster_submit.CustomFramesValue)

    def parameters(self):
        return dict([
            (self.first.name(), self.first),
            (self.last.name(), self.last),
            (self.step.name(), self.step),
            (self.custom_frames.name(), self.custom_frames),
        ])

    def duration(self):
        return int(self.last.resolved()) - int(self.first.resolved())


class CheckFramesJobValue(muster_submit.SettingValue):

    def get_unset_value(self):
        return self._default_value


class PausedValue(muster_submit.SettingValue):

    def get_unset_value(self):
        return self._default_value


class PacketSizeValue(muster_submit.PacketSizeValue):

    def get_unset_value(self):
        return self._default_value


class MusterTemplateSettings(MusterTemplate):
    
    def reset(self):
        self.set(self._default_value)


class MusterJobSettingsGroup(muster_submit.MusterJobSettingsGroup):

    template = flow.Param(None, MusterTemplate)  # type: MusterTemplate
    pool = flow.Param(["GPU"], muster_submit.MultiPoolValue)
    packet_size = flow.Param(1, PacketSizeValue)  # type: PacketSizeValue
    paused = flow.Param(False, PausedValue).ui(editor='bool')
    check_frames_job = flow.Param(True, CheckFramesJobValue).ui(editor='bool',
                                                                tooltip='Create an additionnal Muster job '
                                                                        'with only the first, middle and last frame '
                                                                        'with a high priority.')

    def __init__(self, parent, name):
        super(MusterJobSettingsGroup, self).__init__(parent, name)
        inputs_map = self.get_muster_group()._task.inputs
        # Check the number of input
        if len(inputs_map) > self.root().project().settings.rendering.render_ranch_threshold.get():
            self.pool.set_default_value(["GPU"])

    def parameters(self):
        return dict([
            (self.pool.name(), self.pool),
            (self.priority.name(), self.priority),
            (self.packet_size.name(), self.packet_size),
            (self.paused.name(), self.paused),
            (self.template.name(), self.template),
            (self.check_frames_job.name(), self.check_frames_job)
        ])


class GpuJobSettingsGroup(MusterJobSettingsGroup):
    pool = flow.Param("GPU", muster_submit.PoolValue)


class SubmitBlenderRenderMirror(ActionMirror):

    _work = flow.Parent()
    publish_n_validate = flow.BoolParam(True)

    def __init__(self, parent, name):
        super(SubmitBlenderRenderMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._work.muster.submit)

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
                self._work.file.do_publish("Publish before submitting muster", True)
            elif not vs_system.is_validated(self._work.file):
                self._work.file.validate_last_version.run('')

        return super(SubmitBlenderRenderMirror, self).run(button)


class DoPublishValue(flow.values.BoolValue):
    _work = flow.Parent(3)

    def _fill_ui(self, ui):
        vs_system = self.root().project().versioning_system()
        ui["tooltip"] = "Publish and validate {} before submitting".format(self._work.file.path_basename())
        if not self._work.file.can_publish()[0] and vs_system.is_validated(self._work.file):
            ui["editable"] = False
            ui["tooltip"] += "\nIt's already published and validated"


class SubmitBlenderRender(muster_submit.SubmitAction):
    _work = flow.Parent(2)
    _muster_group = flow.Parent()
    publish_n_validate = flow.BoolParam(True, DoPublishValue)  # type: DoPublishValue

    settings = SmksRelative(default_type=flow.Object).ui(expanded=True)  # type: BlenderJobSettings

    version = flow.Param(muster_submit.SubmitVersion.DEFAULT, muster_submit.SubmitVersion)  # type: muster_submit.SubmitVersion

    use_scene_settings = flow.BoolParam(True)

    def get_blender_scene(self):
        return self._work.file

    def needs_dialog(self):
        return True

    def allow_context(self, context):
        return 'sub_form' not in context

    def get_child_relative_oid(self, relation):
        if relation is SubmitBlenderRender.settings:
            return self._muster_group.settings.oid()

    def reset(self):
        self.settings.reset()

    def as_dict(self):
        """
        Must be implemented to return a dict with all settings.
        :rtype: dict
        """
        settings = self.settings
        settings_dict = settings.as_dict()
        settings_dict['version'] = self.version.resolved()
        settings_dict['use_scene_settings'] = self.use_scene_settings.get()
        return settings_dict

    @contextlib.contextmanager
    def configure_draft(self):
        """
        Must be implemented to configure job with draft parameter and after yield reset original
        parameters
        """
        settings = self.settings
        current_job_settings = settings.job_settings.values()
        current_seq_settings = settings.sequence_settings.values()
        settings.sequence_settings.step.set(int(settings.sequence_settings.duration() * 0.1))
        settings.job_settings.packet_size.set(1)
        error = None
        try:
            yield
        except Exception as e:
            error = e
        finally:
            settings.job_settings.set_dict(current_job_settings)
            settings.sequence_settings.set_dict(current_seq_settings)
        if error:
            raise error


class GoToRenderSettingsAction(flow.Action):
    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class BlenderRenderJobSettings(muster_submit.SettingsGroup):
    render_settings = flow.Child(RenderSettingsGroup)  # type: RenderSettingsGroup
    job_settings = flow.Child(MusterJobSettingsGroup)  # type: MusterJobSettingsGroup
    sequence_settings = flow.Child(SequenceSettingsGroup)  # type: SequenceSettingsGroup
    image_settings = flow.Child(muster_submit.ImageSettingsGroup)  # type: muster_submit.ImageSettingsGroup

    def get_blender_scene(self):
        self.get_muster_group().get_blender_scene()

    def reset(self):
        self.render_settings.reset()
        self.job_settings.reset()
        self.sequence_settings.reset()
        self.image_settings.reset()

    def as_dict(self, namespace=None):
        namespace = (namespace + '.') if namespace is not None else ""
        settings = self.render_settings.as_dict(namespace+"render")
        settings.update(self.job_settings.as_dict(namespace+"job"))
        settings.update(self.sequence_settings.as_dict(namespace+"sequence"))
        settings.update(self.image_settings.as_dict(namespace+"image"))
        return settings


class BlenderMusterGroup(muster_submit.MusterSubmitGroup):

    _asset = flow.Parent(5)
    _task = flow.Parent(3)
    _work = flow.Parent()

    jobs = flow.Child(RenderJobs)  # type: RenderJobs
    submit = flow.Child(SubmitBlenderRender)  # type: SubmitBlenderRender
    settings = flow.Child(BlenderRenderJobSettings)  # type: BlenderRenderJobSettings

    def get_muster_group(self):
        return self

    def get_settings(self):
        return self.submit  # not self.settings because submit has extra attrs

    def get_shot_settings(self):
        return self._asset.get_settings()

    def get_image_settings(self):
        return self._asset.get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font>' \
                   '<br>(do you even have a CAM in the casting ?!?)<br>'

    def get_render_file_object(self):
        try:
            self._work.file.get_direct_read_path()
        except:
            raise RuntimeError("Cannot find valid version of %s" % self._work.file.path_basename())
        return self._work.file

    def get_montage(self):
        return self._work._shot.montage

    def get_render_folders(self):
        from smks_studio.flow.burrow.products.images.render import RenderProduct
        render = self._task.get_product_of_type(RenderProduct, create=True)
        render.main_source.set(self._work.file)
        return render.folder

    def get_dept(self):
        return None

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.blender_edit.get_environment()

    def get_project_path(self):
        return ''

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, render_folders, project_path,
            settings_dict, environment, muster_template_params, inherit_previous_render
    ):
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
        template_id = settings_dict['job.template'] or int(environment.muster_template.get_template_id())

        jobs_ids = []

        settings_override = {"render_use_simplify": use_simplify}

        if settings_dict["job.check_frames_job"]:
            project_name = str(self.root().project().name())
            job_folder_path = ['__Priority', project_name]

            frames = muster.format_frames_value_from_list((int(first), int((int(last) + int(first)) / 2), int(last)))

            jobs_ids += muster.submit_blender_render_job(
                template_id, dept, self._asset.name(),
                scene_object, render_folders, render_basename, version, "", "",
                frames, frame_rate, image_width, image_height, format, use_scene_settings,
                settings_override, environment, muster_template_params,
                layers=layers, pools='GPU', priority=10,
                packet_size=1, paused=False, job_folder_path=job_folder_path,
                job_name_suffix=' CHECK FRAMES'
            )
            # do not rerender these frames
            first += 1
            last += 1

        if not custom_frames:
            frames = muster.format_frames_value_from_range(first, last, step)
        else:
            frames = custom_frames

        jobs_ids += muster.submit_blender_render_job(
            template_id, dept, self._asset.name(),
            scene_object, render_folders, render_basename, version, "", "",
            frames, frame_rate, image_width, image_height, format, use_scene_settings,
            settings_override, environment, muster_template_params, layers=layers,
            pools=pools, priority=priority,
            packet_size=packet_size, paused=paused
        )
        return jobs_ids


class LookdevLastFrameValue(muster_submit.MontageValue):
    _work = flow.Parent(3)

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        from smks_studio.flow.burrow.project.asset import CharTask
        if isinstance(self._work._asset, CharTask):
            return 126
        return 100


class LookdevFirstFrameValue(muster_submit.MontageValue):
    _work = flow.Parent(3)

    def get_montage(self):
        return None

    def get_montage_value(self, montage):
        return 1


class LookdevSequenceSettingsGroup(SequenceSettingsGroup):
    first = flow.Param('', LookdevFirstFrameValue)  # type: LookdevFirstFrameValue
    last = flow.Param('', LookdevLastFrameValue)  # type: LookdevLastFrameValue


class LookdevRenderJobSettings(BlenderRenderJobSettings):
    sequence_settings = flow.Child(LookdevSequenceSettingsGroup)  # type: SequenceSettingsGroup


class LookdevMusterGroup(BlenderMusterGroup):
    settings = flow.Child(LookdevRenderJobSettings)  # type: LookdevRenderJobSettings

    def __init__(self, parent, name):
        super(LookdevMusterGroup, self).__init__(parent, name)

    def get_blender_scene(self):
        return self._work.file

    def get_dept(self):
        return 'Lookdev'

    def get_montage(self):
        return None


class LookdevContextMusterGroup(LookdevMusterGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)


class LightingMusterGroup(BlenderMusterGroup):

    def get_dept(self):
        return 'Lighting'


class LightingContextMusterGroup(LightingMusterGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)


class ConfoAnimMusterGroup(BlenderMusterGroup):
    with flow.group("Settings"):
        job_settings = flow.Child(GpuJobSettingsGroup)  # type: GpuJobSettingsGroup

    def get_dept(self):
        return 'Confo_anim'


class ConfoAnimContextMusterGroup(ConfoAnimMusterGroup):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)
