import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksMap, SmksAction, SmksConnection
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue, ConnectToProdTrackerAction
from smks_studio.flow.burrow.project.asset import CameraAsset, MayaAnimActor
from smks_studio.flow.burrow.project.shot import Montage
from smks_studio.flow.burrow.project.shot import Shots, Shot, ShotCasting, ShotTasks, ShotStatus, LayoutTask, \
    CameraTask, \
    CompTask
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.common.task import OpenProdTracker
from smks_studio.flow.common.entity import Entity
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.settings.timeline import ImportTimelineFileAction
from smks_studio.flow.burrow.project.shot.lighting import MayaLightingTask


class RemoveThisSequenceAction(SmksAction):
    _sequence = flow.Parent()
    _sequences = flow.Parent(2)

    DEFAULT_MESSAGE = 'Please confirm by entering "CONFIRM" in the confirm field.'
    OK = "Remove !"

    confirm = flow.SessionParam(False).ui(editor="bool")

    def run(self, button):
        if button is self.CANCEL:
            return

        if not self.confirm.get():
            self.set_error_message('Please check "Confirm" !')
            return self.get_result(close=False)

        seqs = self._sequences  # store it because the relation will no longer be valid after remove!
        seqs.remove(self._sequence.name())
        seqs.touch()
        return self.get_result(goto=seqs._mng.parent.oid())


class SyncSequenceFromProdTracker(ActionMirror):
    """
    Mirror Action of :class:`SyncShotsFromProdTracker`
    """
    _sequence = flow.Parent()

    only_missing = flow.BoolParam(True)
    update_montage = flow.BoolParam(False)
    _update_castings = flow.BoolParam(False)
    _update_tasks_status = flow.BoolParam(False)
    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"

    def allow_context(self, context):
        False

    def __init__(self, parent, name):
        super(SyncSequenceFromProdTracker, self).__init__(parent, name)
        self.set_mirrored_action(self._sequence.shots.connect_to_prod_tracker_action)

    def _fill_ui(self, ui):
        super(SyncSequenceFromProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON

    def run(self, button):
        self._mirrored._sequence = self._sequence
        self._mirrored.only_missing.set(self.only_missing.get())
        self._mirrored.update_montage.set(self.update_montage.get())
        self._mirrored._update_castings.set(self._update_castings.get())
        self._mirrored._update_tasks_status.set(self._update_tasks_status.get())
        return super(SyncSequenceFromProdTracker, self).run(button)


class MakeMayaCamerasJob(MayaLocalJob):
    """
    Initialize/Reset all shots cameras, get the project default camera and make a scene with this for each shot
    It will create a CameraTask and a CameraMayaProduct in each shot
    """
    _sequence = flow.Parent(2)
    _jobs = flow.Parent()

    force = flow.BoolParam()

    def get_environment_namespace(self):
        return "Maya", "Anim"

    def make_shot_camera(self, worker, shot, cameras, cam_actor, camera_actor_date, bake_path):
        """
        Reset cam task of the given shot and save current maya scene into shot camera
        if cam_actor_date is older than camera shot, then it will skip the export
        """
        from ..shot.anim.camera import CameraMayaProduct
        from smks_studio.flow.burrow.products.maya.baked import CameraBaked

        from smks_studio.utils.file import file_modification_date, copy_file
        from smks_studio.flow.common.dcc_scripts.maya import utils

        shot_camera_task = shot.get_task_of_type(CameraTask, create=True)
        shot_camera_task.scene_cameras.set(cameras + utils.cmds.listRelatives(cameras, parent=True))

        existing_product = shot_camera_task.get_product_of_type(CameraMayaProduct)
        if not self.force.get() and \
                file_modification_date(existing_product.get_direct_read_path()) > camera_actor_date:
            worker.message("SKIP {}, it is up-to-date".format(shot))
            return

        shot_camera_task.inputs.clear()
        shot_camera_task.works.clear()
        shot_camera_task.products.clear()

        shot_camera_task.inputs.add_input_from_product(cam_actor)
        # work = shot_camera_task.works.add_work_from(input, MayaCamWork)  # skip work step
        output = shot_camera_task.products.add_product_from(None, CameraMayaProduct)

        worker.message("Creating Shot Camera {}".format(output))
        utils.save_scene(output.file_path(), worker.message)

        worker.message("Publish {}".format(output))
        output.do_publish("Shot Cam Init", True)

        output = shot_camera_task.products.add_product_from(None, CameraBaked)
        copy_file(bake_path, output.file_path())
        worker.message("Publish {}".format(output))
        output.do_publish("Shot Cam Bake", True)

    def make_camera_scene(self, worker, cam_actor_path, bake_path):
        """
        import camera actor in the scene and parent to a transform "CM_Main" and bake it to bake_path
        :return: found cameras
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake

        maya_settings = self.get_maya_settings_dict()

        utils.open_new_scene("camera.ma", maya_settings, worker.message)

        camera_parent = utils.make_transforms("CM_Main")
        utils.import_file(cam_actor_path, parent=camera_parent, messager=worker.message)
        utils.reap_references(True, worker.message)

        cameras = utils.cmds.listRelatives(camera_parent, allDescendents=True, type="camera")
        if not cameras:
            raise RuntimeError("No camera found !")

        bake.export_alembic_cache(bake_path, cameras, with_cams=True)
        return cameras

    def run_job(self, worker):
        import tempfile

        from smks_studio.utils.file import file_modification_date

        cam = self.root().project().assets.get_default_cam()
        shots = self._sequence.shots.mapped_items()

        cam_actor = cam.get_maya_cam_actor()
        cam_actor_path = cam_actor.get_direct_read_path()
        cam_actor_date = file_modification_date(cam_actor_path)

        bake_path = tempfile.NamedTemporaryFile(suffix="camera_bake.abc", delete=False).name

        worker.set_progress(1, 2 + len(shots), "Init Camera Scene")
        cameras = self.make_camera_scene(worker, cam_actor_path, bake_path)

        for i, shot in enumerate(shots):
            worker.set_progress(2 + i, 1 + len(shots), "Add camera to shot {}".format(shot))
            self.make_shot_camera(worker, shot, cameras, cam_actor, cam_actor_date, bake_path)

    def get_maya_settings_dict(self):
        return self._sequence.get_maya_settings_dict()


class SubmitMayaCamerasJob(RunJobAction):

    _sequence = flow.Parent(2)
    _jobs = flow.Parent()
    force = flow.BoolParam()

    def _configure_job(self, job, button):
        job.force.set(self.force.get())

    def _get_jobs(self, button):
        return self._mng.parent

    def run(self, button):
        if not self.force.get() and not self._jobs.update_is_needed():
            self.set_warning_message("No update to do, if you absolutely want to update, please confirm "
                                     "with the \"force\" checkbox")
            return self.get_result(close=False)
        return super(SubmitMayaCamerasJob, self).run(button)


class MakeMayaCamerasJobs(SingleRunningJobs):
    _sequence = flow.Parent()
    submit = flow.Child(SubmitMayaCamerasJob)

    @classmethod
    def mapped_type(cls):
        return MakeMayaCamerasJob

    def update_is_needed(self):
        from smks_studio.utils.file import file_modification_date
        from ..shot.anim.camera import CameraMayaProduct

        cam = self.root().project().assets.get_default_cam()  # type:  CameraAsset
        shots = self._sequence.shots.mapped_items()

        cam_actor = cam.get_task_of_type(ActorizationTask, create=True)  # type: ActorizationTask
        cam_product = cam_actor.get_product_of_type(MayaAnimActor, create=True)  # type: MayaAnimActor
        source_path = cam_product.get_direct_read_path()
        last_source_update = file_modification_date(source_path)

        to_update = []

        for i, shot in enumerate(shots):
            shot_camera_task = shot.get_task_of_type(CameraTask, create=True)

            existing_product = shot_camera_task.get_product_of_type(CameraMayaProduct)
            if existing_product:
                if file_modification_date(existing_product.get_direct_read_path()) > last_source_update:
                    continue
            to_update.append(shot_camera_task)
        return len(to_update)


class Sequence(Entity):
    TYPENAME = "Sequence"

    SHOT_TYPE = 'Shot'
    ICON = 'sequence'
    FOLDER = ''

    AVAILABLE_TASK_TYPES = {
            LayoutTask.TYPENAME: LayoutTask,
            MayaLightingTask.TYPENAME: MayaLightingTask,
            CompTask.TYPENAME: CompTask
        }
    film = flow.Parent(2).ui(hidden=True)
    sequence = flow.Param("").ui(hidden=True)
    shot = flow.Param("").ui(hidden=True)

    index = flow.Param(0).ui(hidden=True)
    montage = flow.Child(Montage)
    status = flow.Child(ShotStatus).ui(hidden=True)
    connect = flow.Child(ConnectToProdTrackerAction)
    casting = flow.Child(ShotCasting).ui(show_filter=True)
    tasks = flow.Child(ShotTasks).ui(inline_view=True, default_height=100, expanded=True)
    shots = flow.Child(Shots).ui(expanded=True, default_height=300)

    explore = flow.Child(ExploreEditAction)

    with flow.group("Seq Actions"):
        remove_sequence = flow.Child(RemoveThisSequenceAction).ui(hidden=True)

    with flow.group("Prod Tracker"):
        connect_to_prod_tracker_action = flow.Child(ConnectToProdTrackerAction)
        open_prod_tracker = flow.Child(OpenProdTracker).ui(hidden=True)
        # sync_from_prod_tracker = flow.Child(SyncSequenceFromProdTracker)

    with flow.group("Pipe Stuff"):
        make_maya_cameras = flow.Child(MakeMayaCamerasJobs)

    def __init__(self, parent, name):
        super(Sequence, self).__init__(parent, name)

    def get_task_order(self, task):
        return Shot.TASKS_ORDER.get(task.__class__, 50) + (1 if 'confo' in task.name().lower() else 0)

    def is_sequence(self):
        return True

    def is_master_shot(self):
        return True

    def get_keyshot(self):
        return self

    def get_sequence(self):
        """
        compatibility with Shot class
        """
        return self

    def get_montage(self):
        return self.montage

    def get_settings(self):
        return self.film.get_settings()

    def get_maya_settings_dict(self):
        settings = self.film.get_settings().get_maya_settings_dict()
        first, last = self.montage.get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def available_task_types(self):
        return self.AVAILABLE_TASK_TYPES

    def files_prefix(self):
        return "{}_{}_{}".format(self.root().project().name(), self.get_film().name(), self.name())

    def get_sequence_shots(self, get_sorted=True):
        shots = self.shots.mapped_items()
        if get_sorted:
            shots = sorted(shots, key=lambda shot: shot.montage.first.get())
        return shots

    def get_scene_range(self):
        return self.montage.get_scene_range()

    def get_casting(self):
        return self.casting

    def get_casting_info(self, base_casting=None):
        '''
        Return a dict of:
             casted_id -> [bank, asset_type, name, index, namespace, for_anim]

        Used by some clients with client.cmds.Projects.call()
        '''
        return self.get_casting().get_casting_info(base_casting)

    def get_shots_info(self, base_casting=None):
        '''
        Returns a list of:
            {'name': str, 'first': int, 'last': int, 'casting': <casting_info>, 'anim_scene':str}
        where <casting_info> is the same format as returned by self.get_casting_info()

        Used by some clients with client.cmds.Projects.call()
        '''
        ret = []
        for shot in self.get_sequence_shots():
            ret.append(
                {
                    'name': shot.name(),
                    'first': shot.montage.first.get(),
                    'last': shot.montage.last.get(),
                    'casting': shot.get_casting_info(base_casting),
                    'anim_scene': shot.path(),
                }
            )
        return ret

    def set_shots_info(self, info):
        '''
        Update some Montage objectslib.
        the 'infos' argument must match the return value of self.get_shots_info()
        (the anim_scene key is not used and can be missing)
        '''
        from smks_studio.flow.burrow.project.set import Set
        logger = logging.getLogger('kabaret.smks_studio')
        errors = []
        flow_actor = self.root().session().get_actor("Flow")

        for shot_info in info:
            shot_name = shot_info.get('name')
            try:
                shot = self.shots.get_mapped(shot_name)
            except flow.MissingChildError:
                shot = self.shots.add(shot_name)
            if 'first' in shot_info:
                shot.montage.first.set(shot_info['first'])
            if 'last' in shot_info:
                shot.montage.last.set(shot_info['last'])

            current_casting_namespaces = shot.casting.mapped_names()
            casted_infos = shot_info.get('casting', [])
            for namespace, item in casted_infos.items():
                if namespace not in current_casting_namespaces:
                    asset = None

                    try:
                        asset = flow_actor.get_object(item["asset_oid"])
                    except Exception as e:
                        logger.debug("error when getting {}:{}".format(item, e))
                        asset = None


                    if asset:
                        try:
                            shot.casting.add_asset(asset, item["ref_id"])
                        except ValueError:
                            pass
                    else:
                        errors.append('Error Gettting asset from info {}'.format(item))

            for ns in current_casting_namespaces:
                if ns not in casted_infos:
                    shot.casting.remove(ns)
            shot.casting.touch()

        if errors:
            logger.error("Following errors occurred:\n - " + '\n - '.join(errors))

    def get_cameras(self):
        # TODO: set camera name from CameraTask
        camera_task = self.get_task_of_type(CameraTask)
        return ["*%s*:CM*" % self.name(), "*%s*:*:CM*" % self.name(), "*%s*:supa_cam*" % self.name(),
                "*%s*:camera*" % self.name()]

    def get_film(self):
        return self.film

    def scene_description_id_matching(self, for_asset_parent=None):
        """
        :return: a dict of (item_child_namespace -> item_real_namespace) for each casting item
        """
        id_matching = dict()
        for item in self.casting.mapped_items():
            if for_asset_parent and item.parent.get() is not for_asset_parent:
                continue
            child_id = item.child_id.get()
            asset_name, id = self.casting.split_namespace(item.name())
            if child_id:
                id_matching[self.casting.make_namespace(asset_name, child_id)] = item.name()
        print("ID matching", id_matching)
        return id_matching

    def full_name(self):
        return "{}_{}".format(self.get_film().name(), self.name())

    def connect_to_prod_tracker(self, update_children=True):
        """
        Connects the sequence to prod tracker
        :param bool update_children: If True, also updates the tasks and shots of the sequence
        """
        from smks_studio.utils.time import frames_to_timecode
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        prod_tracker_settings = project.admin.production_tracker
        film_name = self.get_film().name()
        sequence_name = self.name()
        shot_name = prod_tracker_settings.sequence_name.get()
        start_frame = self.montage.first.get()
        last_frame = self.montage.last.get()
        frame_count = self.montage.nb_frames.get()
        frame_rate = self.get_settings().image.frame_rate.get()
        timecode = frames_to_timecode(frame_count, frame_rate, milliseconds=False)

        metadata = dict(
            seq_in=start_frame,
            seq_out=last_frame,
            frame_in=start_frame,
            frame_out=last_frame,
            shot_in=self.montage.get_scene_range()[0],
            shot_out=self.montage.get_scene_range()[1],
            duration="%02dmin %02ds %02df" % timecode[1:],
            fps=frame_rate
        )
        shot = prod_tracker.ensure_shot_exists(film_name, sequence_name, shot_name, **metadata)
        self.set_prod_tracker_id(shot["id"])

        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        logger.debug("Successfully connected sequence '{}' to prod tracker".format(self.name()))
        if update_children:
            # Connect all shots of sequence
            for shot in self.shots.mapped_items():
                shot.connect_to_prod_tracker()

            # Also connect all tasks of sequence
            for task in self.tasks.mapped_items():
                task.connect_to_prod_tracker()

        casting_dict = {}  # group id with number of occurrences
        for item in self.casting.mapped_items():
            item_id = item.casted.get().get_prod_tracker_id()
            if item_id != 0:
                if item_id in casting_dict:
                    casting_dict[item_id] = casting_dict[item_id] + 1
                else:
                    casting_dict[item_id] = 1

        casting_kitsu = []  # format information for kitsu
        for key in casting_dict.keys():
            casting_kitsu.append({"asset_id": key, "nb_occurences": casting_dict[key]})

        try:
            prod_tracker.set_casting(shot, casting_kitsu)
        except Exception as e:
            self.logger.debug(e)

    def unit_test(self):
        self.shots.add_task.task_name.set("SH0010")
        self.shots.add_task.connect_to_prod_tracker.set(False)
        self.shots.add_task.run(self.shots.add_task.OK)

    def ingest_clip(self, timeline, clip, nomenclature, update_prod_tracker):
        """
        Ingests a clip from a .otio file to make it a shot and update kabaret data.
        :param timeline: otio timeline
        :param otio.schema.Clip clip: otio clip
        :param dict{str} nomenclature: Dict containing project, film, sequence, and shot names
        :param bool update_prod_tracker: If True, updates prod tracker with clip data
        """
        from smks_studio.utils.time import frames_to_timecode
        logger = logging.getLogger("kabaret.smks_studio")

        clip_name = clip.name
        clip_name = clip_name.split(".")[0]

        project_name = nomenclature["project_name"]
        film_name = nomenclature["film_name"]
        sequence_name = nomenclature["sequence_name"]
        shot_name = nomenclature["shot_name"]

        # Checking if clip is related to this film
        if not project_name == self.root().project().name():
            logger.debug("Project name '{}' is not matching '{}' for clip '{}', skipping.".format(
                project_name, self.root().project().name(), clip_name)
            )
            return
        if not film_name == self.get_sequence().get_film().name():
            logger.debug("Film name '{}' is not matching '{}' for clip '{}', skipping.".format(
                film_name, self.get_sequence().get_film().name(), clip_name)
            )
            return
        if not sequence_name == self.get_sequence().name():
            logger.debug("Sequence name {} is not matching '{}' for clip '{}', skipping".format(
                clip_name, self.get_sequence().name(), clip_name)
            )
            return

        if not shot_name:
            logger.debug("Shot name is empty for clip '{}', skipping".format(clip_name))
            return

        try:
            shot = self.shots.get_mapped(shot_name)
        except flow.MappedNameError:
            shot = self.shots.add(shot_name)

        shot_time_range = timeline.range_of_child(clip)
        shot_range = (shot_time_range.start_time.value, shot_time_range.end_time_inclusive().value)
        shot.montage.first.set(shot_range[0])
        shot.montage.last.set(shot_range[1])
        self.update_sequence_montage_from_shots()

        if update_prod_tracker:
            shot.connect_to_prod_tracker()

        shot.touch()
        self.touch()

    def update_sequence_montage_from_shots(self):
        first_frames = [shot.montage.first.get() for shot in self.shots.mapped_items()]
        last_frames = [shot.montage.last.get() for shot in self.shots.mapped_items()]
        if first_frames and last_frames:
            self.montage.first.set(min(first_frames))
            self.montage.last.set(max(last_frames))


class CreateSequenceAction(SmksAction):
    ICON = 'add'
    CHARACTER_LIMIT = 16
    OK = 'Create'
    DEFAULT_MESSAGE = f"Create a new sequence\nCharacter limit: {CHARACTER_LIMIT}"

    _sequences = flow.Parent()

    sequence_name = flow.Param('SEQ001')
    connect_to_prod_tracker = indexed_relation(flow.Param(True, SendToProdTrackerValue), 10).ui(
        tooltip="Creates the sequence in production tracker if it does not already exist"
    )


    def get_buttons(self):
        from smks_kabaret.flow.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()

        buttons = super(CreateSequenceAction, self).get_buttons()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating a sequence !</b></orange>")
        return buttons

    def run(self, button):
        if button == self.CANCEL:
            return

        seq_name = str(self.sequence_name.get())  # cannot use unicode in **kwargs :/
        if len(seq_name) > self.CHARACTER_LIMIT:
            self.set_error_message(f"Sequence name can't have more than {self.CHARACTER_LIMIT} characters")
            return self.get_result(close=False)

        new_seq = self._sequences.add(seq_name)
        project = self.root().project()

        # Connect to prod tracker
        # We add a shot in the corresponding prod tracker's sequence with the name
        # contained in self.root().project().admin.production_tracker.sequence_name

        if self.connect_to_prod_tracker.get() and project.admin.production_tracker.is_enabled():
            new_seq.connect_to_prod_tracker()

        self.message.set("Sequence {} created.".format(seq_name))

        self._sequences.touch()


class Sequences(SmksMap, FolderMixin):
    ICON = 'sequence'
    project = flow.Parent()
    FOLDER = 'SHOTS'
    film = flow.Parent()

    import_timeline_action = flow.Child(ImportTimelineFileAction).ui(label="Import Timeline File")
    create_sequence = flow.Child(CreateSequenceAction)

    @classmethod
    def mapped_type(cls):
        return Sequence

    def columns(self):
        return ["Name", "Connected"]

    def _fill_row_cells(self, row, item):
        from smks_studio.utils import color

        row['Name'] = item.name()
        if item.is_connected():
            message = "<font color={}>Yes<font/>".format(color.VALID_COLOR)
        else:
            message = "<font color={}>No<font/>".format(color.SECONDARY_COLOR)
        row["Connected"] = message

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            return

        film_departments = (UserDepartments.ANIM, UserDepartments.LIGHTING, UserDepartments.FX)
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in film_departments)

    def path_basename(self):
        return super(Sequences, self).path_basename().upper()

    def get_film(self):
        return self.film

    def import_timeline_file(self, file, nomenclature_template, update_prod_tracker=False):
        import opentimelineio as otio
        from smks_studio.flow.common.settings.timeline import parse_clip_nomenclature
        logger = logging.getLogger("kabaret.smks_studio")
        timeline = otio.adapters.read_from_file(
            filepath=file,
            adapter_name="cmx_3600"
        )

        for track in timeline.video_tracks():
            for i, item in enumerate(track):
                if isinstance(item, otio.schema.Clip):
                    clip_name = item.name
                    clip_name = clip_name.split(".")[0]
                    nomenclature = parse_clip_nomenclature(
                        pattern=nomenclature_template,
                        input_string=clip_name
                    )

                    project_name = nomenclature["project_name"]
                    film_name = nomenclature["film_name"]
                    sequence_name = nomenclature["sequence_name"]

                    # Checking if clip is related to this film
                    if not project_name == self.root().project().name():
                        logger.debug("Project name '{}' is not matching '{}' for clip '{}', skipping.".format(
                            project_name, self.root().project().name(), clip_name)
                        )
                        continue
                    if not film_name == self.get_film().name():
                        logger.debug("Film name '{}' is not matching '{}' for clip '{}', skipping.".format(
                            film_name, self.get_film().name(), clip_name)
                        )
                        continue
                    if not sequence_name:
                        logger.debug("Sequence name is empty for clip '{}', skipping".format(clip_name))
                        continue

                    try:
                        sequence = self.get_mapped(sequence_name)
                    except flow.MappedNameError:
                        sequence = self.add(sequence_name)
                    sequence.ingest_clip(timeline, item, nomenclature, update_prod_tracker)

            self.touch()


