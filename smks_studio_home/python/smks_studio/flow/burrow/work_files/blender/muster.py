# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import contextlib

from kabaret import flow
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.muster import submit as muster_submit
from smks_studio.flow.muster.render_jobs import RenderJobs

from smks_studio.flow.common.action.environment import MusterTemplate
from smks_studio.flow.common.action.environment.blender_env import BlenderEnvironment


class EngineValue(muster_submit.SettingValue):

    def get_default_value(self):
        return self.root().project().settings.rendering.blender_farm.engine.get()


class FormatValue(muster_submit.SettingValue):

    def get_default_value(self):
        return self.root().project().settings.rendering.format.get()


class RenderSettingsGroup(muster_submit.SettingsGroup):

    cam_name = flow.Param('')
    engine = flow.Param('', EngineValue)
    format = flow.Param('', FormatValue)

    def as_dict(self, namespace=None):
        if namespace is None:
            namespace = 'render'
        return self._with_namespace(namespace, dict(
            cam_name=self.cam_name.get(),
            engine=self.engine.resolved(),
            format=self.format.resolved(),
        ))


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


class JobSettingsGroup(muster_submit.JobSettingsGroup):

    _submit = flow.Parent(1)

    template = flow.Param(None, MusterTemplate)
    pool = flow.Param(["GPU"], muster_submit.MultiPoolValue)
    packet_size = flow.Param(1, PacketSizeValue)
    paused = flow.Param(False, PausedValue).ui(editor='bool')
    check_frames_job = flow.Param(True, CheckFramesJobValue).ui(editor='bool', tooltip='Create an additionnal Muster job with only the first, middle and last frame with a high priority.')

    def __init__(self, parent, name):
        super(JobSettingsGroup, self).__init__(parent, name)
        inputs_map = self._submit._work._task.inputs
        # Check the number of input
        if len(inputs_map) > self.root().project().settings.rendering.render_ranch_threshold.get():
            self.pool.set_default_value(["GPU"])
        pass

    def parameters(self):
        return dict([
            (self.pool.name(), self.pool),
            (self.priority.name(), self.priority),
            (self.packet_size.name(), self.packet_size),
            (self.paused.name(), self.paused),
            (self.template.name(), self.template),
            (self.check_frames_job.name(), self.check_frames_job)
        ])


class GpuJobSettingsGroup(JobSettingsGroup):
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


class SubmitBlenderRender(muster_submit.SubmitAction):
    _work = flow.Parent(3)
    _muster_group = flow.Parent()

    render_settings = flow.Child(RenderSettingsGroup)
    job_settings = flow.Child(JobSettingsGroup)
    sequence_settings = flow.Child(SequenceSettingsGroup)
    image_settings = flow.Child(muster_submit.ImageSettingsGroup)

    version = flow.Param(muster_submit.SubmitVersion.DEFAULT, muster_submit.SubmitVersion)
    use_scene_settings = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def allow_context(self, context):
        return True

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


class GoToRenderSettingsAction(flow.Action):
    render = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self.render.submit.oid())


class BlenderMusterGroup(muster_submit.MusterSubmitGroup):

    _asset = flow.Parent(5)
    _task = flow.Parent(3)
    _work = flow.Parent()

    jobs = flow.Child(RenderJobs)
    goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(SubmitBlenderRender)

    def get_muster_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_shot_settings(self):
        return self.root().project().get_settings()

    def get_image_settings(self):
        return self.root().project().get_settings().image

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
        cam_name = settings_dict['render.cam_name']
        engine = settings_dict['render.engine']
        frame_rate = settings_dict['image.frame_rate']
        format = settings_dict['render.format']

        render_basename = render_folders.path_basename() + ".####"
        template_id = settings_dict['job.template'] or int(environment.muster_template.get_template_id())

        if self.submit.job_settings.check_frames_job.get():
            project_name = str(self.root().project().name())
            job_folder_path = ['__Priority', project_name]

            frames = muster.format_frames_value_from_list((int(first), int((int(last) + int(first)) / 2), int(last)))

            muster.submit_blender_render_job(
                template_id, dept, self._asset.name(),
                scene_object, render_folders, render_basename, version, engine, cam_name,
                frames, frame_rate, image_width, image_height, format, use_scene_settings,
                environment, muster_template_params, pools='GPU', priority=10,
                packet_size=1, paused=False, job_folder_path=job_folder_path
            )

        if not custom_frames:
            frames = muster.format_frames_value_from_range(first, last, step)
        else:
            frames = custom_frames

        job_ids = muster.submit_blender_render_job(
            template_id, dept, self._asset.name(),
            scene_object, render_folders, render_basename, version, engine, cam_name,
            frames, frame_rate, image_width, image_height, format, use_scene_settings,
            environment, muster_template_params, pools=pools, priority=priority,
            packet_size=packet_size, paused=paused
        )
        return job_ids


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
    first = flow.Param(None, LookdevFirstFrameValue)
    last = flow.Param(None, LookdevLastFrameValue)


class LookdevMusterGroup(BlenderMusterGroup):
    sequence_settings = flow.Child(LookdevSequenceSettingsGroup)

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
        job_settings = flow.Child(GpuJobSettingsGroup)

    def get_dept(self):
        return 'Confo_anim'


class ConfoAnimContextMusterGroup(ConfoAnimMusterGroup):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)
