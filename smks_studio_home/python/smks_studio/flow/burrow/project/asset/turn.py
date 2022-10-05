from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction, GenericRemoveFromMapAction
from smks_studio.flow.burrow.products.images.render import RenderFolder
from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.burrow.work_files.blender.dispatcher import SequenceSettingsGroup, \
    RenderSettingsGroup
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.work_files.nuke import NukeWork
from smks_studio.flow.common.dispatcher.render_jobs import RenderJobs
from smks_studio.flow.common.dispatcher.submit import DispatcherSubmitGroup, SubmitAction
from smks_studio.flow.common.dispatcher.submit import ImageSettingsGroup
from smks_studio.flow.common.dispatcher.submit import JobSettingsGroup
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.global_resources import GlobalResourcesProject
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.utils.flow_utils import ActionMirror


class TurnScene(flow.Object):
    pass


class MayaTurnScene(MayaWork):
    ICON = "maya"
    pass


class BlenderTurnScene(BlenderWork):
    ICON = "blender"
    _task = flow.Parent(3)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from .lookdev import LookdevBlenderProduct

        import bpy

        # Ensure it's versioned
        self.file.add_to_versioning()

        # Open the render set
        scene = self.root().project().settings.lookdev.default_blender_render_set.get()
        render_sets = self.root().session().get_actor('Flow').get_object(
            GlobalResourcesProject.NAME).blender_render_sets
        render_set = render_sets[scene]
        bpy.ops.wm.open_mainfile(filepath=render_set.path())

        # Create host collection
        default_collection = blender_utils.create_collection(self.default_collection_name())
        blender_utils.set_active_collection(default_collection.name)

        # Reference last published lookdev blender product
        lookdev_product = None
        for output_name in self._task.outputs.mapped_names():
            output = self._task.outputs[output_name]
            if isinstance(output, LookdevBlenderProduct):
                lookdev_product = output.get_direct_read_path()

        blender_utils.reference_external_scene(lookdev_product, messager=worker.message)

        # Save file
        work_path = self.file.working_path()
        blender_utils.save_scene(work_path, messager=worker.message)

        # Publish if needed
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())


class SubmitBlenderRender(SubmitAction):
    render_settings = flow.Child(RenderSettingsGroup)
    job_settings = flow.Child(JobSettingsGroup)  # type: JobSettingsGroup
    sequence_settings = flow.Child(SequenceSettingsGroup)
    image_settings = flow.Child(ImageSettingsGroup)

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings.update(self.sequence_settings.as_dict('sequence'))
        settings.update(self.image_settings.as_dict('image'))
        settings.update(self.render_settings.as_dict('render'))
        settings['version'] = self.version.resolved()
        settings['use_scene_settings'] = self.use_scene_settings.get()
        return settings


class BlenderTurnSubmitGroup(DispatcherSubmitGroup):
    _asset = flow.Parent(3)
    _turn = flow.Parent()  # type: AssetTurn

    jobs = flow.Child(RenderJobs)
    # goto_settings = flow.Child(GoToRenderSettingsAction)
    submit = flow.Child(SubmitBlenderRender)

    def get_dispatcher_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_montage(self):
        return None

    def get_shot_settings(self):
        return self._asset.get_settings()

    """def get_shot_settings(self):
        return self._asset.get_settings()

    def get_image_settings(self):
        return self._asset.get_settings().image"""

    """def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'"""

    def get_render_file_object(self):
        return self._turn.turn_scene  # .get_direct_read_path()

    def get_render_folders(self):
        return self._turn.render_folder

    def get_dept(self):
        return None

    """def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()"""

    def get_environment(self, scene_object):
        return None  # scene_object.edit.get_environment()

    """def get_project_path(self):
        return ''"""

    """def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._task.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._task.oid())

    def get_job_prefix(self):
        return "{}_{}/".format(
            self.root().project().name(), self._asset._film.name()
        )"""

    def _submit_job(self, dispatcher, project_name, project_tools_path, dept, scene_object,
                    vrak_object, render_folders, project_path, settings_dict, environment,
                    inherit_previous_render, job_start_callback_oid, job_end_callback_oid):
        print("SUBMIT JOB")

        import pprint
        pprint.pprint(settings_dict)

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
        template_id = settings_dict['job.template'] or int(
            environment.muster_template.get_template_id())

        jobs_ids = []

        settings_override = {"render_use_simplify": use_simplify}

        if not custom_frames:
            frames = dispatcher.format_frames_value_from_range(first, last, step)
        else:
            frames = custom_frames

        job_prefix = self.get_job_prefix()

        jobs_ids += dispatcher.submit_blender_render_job(
            template_id, dept, scene_object,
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


class SubmitTurnMirrorAction(ActionMirror):
    _turn = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitTurnMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._turn.dispatcher.submit)

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._mirrored.CANCEL:
            return
        return super(SubmitTurnMirrorAction, self).run(button)


class MayaTurnSubmitGroup(DispatcherSubmitGroup):
    ICON = "deadline"
    pass


class TurnSceneTypeValue(flow.values.ChoiceValue):
    SCENE_TYPES = {cls.__name__: cls for cls in [
        BlenderTurnScene,
        MayaTurnScene
    ]}

    @classmethod
    def get_type(cls, turn_type):
        return cls.SCENE_TYPES[turn_type]

    def choices(self):
        return list(self.SCENE_TYPES.keys())


class InitializeAssetTurnAction(SmksAction):
    _turn = flow.Parent()  # type: AssetTurn
    _task = flow.Parent(3)
    turn_type_name = flow.Param("", TurnSceneTypeValue)

    def needs_dialog(self):
        return True

    def run(self, button):
        if button is self.CANCEL:
            return

        self._turn.initialize_with_type(self.turn_type_name.get())
        self._turn.touch()


class AssetTurnScenes(SmksMap, FolderMixin):
    @classmethod
    def mapped_type(cls):
        return Work


class AssetTurn(SmksObject, FolderMixin):
    turn_scene = flow.Child(Work).injectable()
    nuke_scene = flow.Child(NukeWork)
    render_folder = flow.Child(RenderFolder)

    turn_type_name = flow.Param("", TurnSceneTypeValue).ui(hidden=True)

    # Actions
    initialize = flow.Child(InitializeAssetTurnAction)
    remove = flow.Child(GenericRemoveFromMapAction)

    dispatcher = flow.Child(DispatcherSubmitGroup).injectable()
    submit = flow.Child(SubmitTurnMirrorAction)

    def initialize_with_type(self, turn_type_name):
        self.turn_type_name.set(turn_type_name)

    def _injection_provider(self, slot_name, default_type):
        # It's not initialized yet
        turn_type_name = self.turn_type_name.get()
        if turn_type_name not in TurnSceneTypeValue.SCENE_TYPES:
            return None

        turn_type = TurnSceneTypeValue.get_type(turn_type_name)

        if default_type is Work:
            return turn_type
        elif default_type is DispatcherSubmitGroup:
            submit_groups = {
                BlenderTurnScene: BlenderTurnSubmitGroup,
                MayaTurnScene: MayaTurnSubmitGroup
            }
            return submit_groups[turn_type]


class AddAssetTurnAction(SmksAction):
    _turns = flow.Parent()
    turn_name = flow.Param("new_turn")
    turn_type_name = flow.Param("", TurnSceneTypeValue)

    def needs_dialog(self):
        return True

    def run(self, button):
        if button is self.CANCEL:
            return

        turn = self._turns.add(self.turn_name.get())
        turn.initialize_with_type(self.turn_type_name.get())

        self._turns.touch()


class AssetTurns(SmksMap, FolderMixin):
    add_turn = flow.Child(AddAssetTurnAction)

    def __init__(self, parent, name):
        super(AssetTurns, self).__init__(parent, name)

        if len(self.mapped_names()) == 0:
            self.add("intern")
            self.add("client")

    @classmethod
    def mapped_type(cls):
        return AssetTurn

    def columns(self):
        return ['Name', 'Date']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()

        """row['Type'] = type(item.turn_scene).__name__ if initialized else "Not initialized"

        if initialized:
            date = item.turn_scene.file.last_modification.get()
            if date:
                row['Date'] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row['Date'] = "?"""""

    def path_basename(self):
        return "TURNS"
