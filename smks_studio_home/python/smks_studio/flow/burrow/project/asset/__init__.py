"""
Asset Module
"""
import getpass
import logging
import os
import datetime
import json

from kabaret import flow
from kabaret.app import resources

from smks_kabaret import flow as smks_flow
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, MayaLocalJob
from smks_kabaret.flow import SmksObject, SmksAction, SmksConnection, indexed_relation
from smks_kabaret.flow.user import UserType
from smks_kabaret.utils import copy_child
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue, ConnectToProdTrackerAction
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.settings.montage import Montage
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_studio.flow.common.settings.project_settings import Settings
from smks_studio.flow.common.task import OpenProdTracker
from smks_studio.flow.common.task import TaskStatusValue, AssignedUser, STATUS_DONE, ChangeTaskTypeAction
from smks_studio.flow.common.task import UpdateFromProdTracker
from smks_studio.flow.common.task.tasks import AddTask, TaskName
from smks_studio.flow.common.task.tasks import Tasks
from smks_studio.flow.common.entity import Entity, EntityWithCastingAndMontage
from smks_studio.utils import color
from smks_studio.utils.flow_utils import ActionMirror
from .asset_task import AssetProductTask
from .camera import MakeCameraJobs, SubmitMakeCameraJob
from .shading import MayaShadingTask, MayaRenderActor, MayaProxyActor
from .mod import ModTask
from .role import AssetRoleValue
from .rig import RigTask, MayaLayoutActor, MayaAnimActor, MayaGPUActor
from .facial import FacialTask
from .groom import GroomAssetTask
from .texturing import TexturingTask
from ..casting import Casting, CastInAssets, CastInSets, CastInShots, CastInSequences
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckModel, SanityCheckResult
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State


class IngestAction(ActionMirror):
    _asset = flow.Parent()
    source_folder = flow.Param("").ui(editor="path", mode="d+")

    def __init__(self, parent, name):
        super(IngestAction, self).__init__(parent, name)
        try:
            self.set_mirrored_action(self._asset.get_task("Ingest").ingest_folder)
        except:
            pass

    def get_buttons(self):
        self.source_folder.set(self._mirrored.source_folder.get())
        return super(IngestAction, self).get_buttons()

    def run(self, button):
        self._mirrored.source_folder.set(self.source_folder.get())
        return super(IngestAction, self).run(button)


class AssetTasksChoices(SmksMultiChoice):
    def unfiltered_choices(self):
        return [
            ModTask.TYPENAME,
            RigTask.TYPENAME,
            FacialTask.TYPENAME,
            TexturingTask.TYPENAME,
            GroomAssetTask.TYPENAME,
            MayaShadingTask.TYPENAME
        ]


class AssetTasks(Tasks):
    _asset = flow.Parent()
    TASK_COLORS = {
        ModTask.TYPENAME: (133, 66, 66, 255),
        RigTask.TYPENAME: (155, 134, 69, 255),
        FacialTask.TYPENAME: (69, 155, 69, 255),
        TexturingTask.TYPENAME: (69, 130, 155, 255),
        GroomAssetTask.TYPENAME: (91, 69, 155, 255),
        MayaShadingTask.TYPENAME: (155, 69, 154, 255),
    }

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name()
        ))

    def _filter_item(self, item_name, filters, extra_filters):
        if item_name.lower() in ["asset_status"]:
            return None

        item = super(AssetTasks, self)._filter_item(item_name, filters, extra_filters)
        if item:
            if not self._show_done and item.status.get() == STATUS_DONE:
                return None
        return item

    def get_asset(self):
        return self._asset


class AssetStatus(TaskStatusValue):

    def update_from_prod_tracker(self):
        try:
            task = self._task.tasks.get_mapped("Asset_status")
        except flow.MappedNameError:
            return

        task_id = task._prod_tracker_id.get()
        if task_id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                self.set(prod_tracker.get_tracked_task(task_id))
            except Exception:
                pass


class AssetAssignedUser(AssignedUser):

    def update_from_prod_tracker(self):
        try:
            task = self._task.tasks.get_mapped("Asset_status")
        except flow.MappedNameError:
            return

        task_id = task._prod_tracker_id.get()
        if not task_id:
            return
        prod_tracker = self.root().project().production_tracker_client()
        user = prod_tracker.get_task_assigned_user(task_id)
        if user:
            try:
                user = self.root().project().get_user(user['name'])
            except flow.MappedNameError:
                user = None
            else:
                self.set(user)


class OpenAssetProdTracker(OpenProdTracker):

    def run(self, button):
        id = self._task._prod_tracker_id.get()
        if not id:
            return
        prod_tracker = self.root().project().production_tracker_client()

        os.startfile(prod_tracker.get_asset_link(id))


class AssetSourcesFolder(Browser):
    asset = flow.Parent()

    def get_root_path(self):
        return self.asset.path() + '/' + self.name()


class ChangeAssetTypeAction(ChangeTaskTypeAction):
    from smks_kabaret.flow.user import UserType

    USER_RESTRICTION = UserType.SUP


class PackValue(flow.values.ChoiceValue):
    parent = flow.Parent()
    ICON = "package"

    def choices(self):
        project = self.root().project()
        packs = [project.name()]
        for film in project.films.mapped_names():
            packs.append(film)

        return packs


class ChangePack(SmksAction):
    from smks_kabaret.flow import SmksRelative
    _asset = flow.Parent()
    _assets = flow.Parent(2)
    pack = SmksRelative()

    ICON = "package"

    def get_child_relative_oid(self, relation):
        if relation is ChangePack.pack:
            # be sure to use correctly class attributes cause it refer to the Relation
            return self._assets.add_asset.pack.oid()

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return
        else:
            self._asset.change_pack(self.pack.get())
            self._asset.root().project().assets.touch()


class AssetMontage(Montage):

    def get_render_range(self):
        # TODO: make it dynamics
        return 1, 250


class SanityCheckBatchTaskChoice(SmksMultiChoice):

    def unfiltered_choices(self):
        return Asset.TASK_TYPES_NAMES


class MultiSanityChecksJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return MultiSanityChecksJob


class MultiSanityChecksJob(MayaLocalJob):
    project = flow.Parent(2)
    tasks = flow.Param([], SanityCheckBatchTaskChoice)

    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.sanity_checks_results = {}

    def run_job(self, worker):
        assets = self.project.assets.mapped_items()
        worker.set_log_filename(self.get_log_filename())
        total_steps = len(assets) + 1

        for i, asset in enumerate(self.project.assets.mapped_items()):
            sanity_checks_results = {}
            for task_name in self.tasks.get():
                message = "Executing <font color={}>{}</font> sanity checks for asset <font color={}>{}</font>"

                worker.set_progress(
                    i + 1,
                    total_steps,
                    message.format(
                        color.WARNING_COLOR,
                        MayaShadingTask.TYPENAME,
                        color.INFO_COLOR,
                        asset.name()
                    )
                )
                task_type = asset.AVAILABLE_TASK_TYPES.get(task_name)

                sanity_check_results = asset.execute_sanity_checks_for_task(task_type)
                for sanity_check_name, sanity_check_result in sanity_check_results.items():
                    state = sanity_check_result.state
                    message = sanity_check_result.message
                    found_items = sanity_check_result.found_items

                    sanity_checks_results[sanity_check_name] = {
                        "task": task_name,
                        "state": state,
                        "message": message,
                        "found_items": found_items
                    }
            self.sanity_checks_results[asset.name()] = sanity_checks_results

        sanity_checks_results_file = self.project.sanity_checks_results
        sanity_checks_results_file.add_to_versioning()

        with open(sanity_checks_results_file.path(), "w") as file:
            for asset_name, sanity_check_results in self.sanity_checks_results.items():
                line = asset_name
                for sanity_check_name, sanity_check_result in sanity_check_results.items():
                    task = sanity_check_result.get("task")
                    state = sanity_check_result.get("state")
                    if state == State.VALID:
                        continue
                    line += " | " + task + "-" + sanity_check_name + ":" + state.value
                line += "\n"
                if not line == asset_name + "\n":
                    file.write(line)

        sanity_checks_results_file.do_publish("", True)
        worker.set_progress(100, 100, "Done executing sanity checks")

    def get_log_filename(self, new_log=False):
        if not new_log and self.log_filename.get():
            return self.log_filename.get()

        parent_path = self.project.path()
        # use leading '.' to avoid versioning
        log_path = os.path.abspath(parent_path + "/.log_files/." + self.name() + ".log")
        i = 0
        while os.path.isfile(log_path):
            # use leading '.' to avoid versioning
            log_path = os.path.abspath(parent_path + "/.log_files/." + self.name() + "__%d.log" % i)
            i = i + 1
        self.log_filename.set(log_path)
        return log_path

    def final(self):
        date = datetime.datetime.fromtimestamp(self.timestamp.get()).strftime('%Hh%M')

        for asset_name, sanity_checks_results in self.sanity_checks_results.items():
            for sanity_check_name, sanity_check_result in sanity_checks_results.items():
                task = sanity_check_result.get("task")
                state = sanity_check_result.get("state")
                message = sanity_check_result.get("message")
                job_status = self.get_job_status_from_check_state(state)
                status_label = "<b><font color={}>{}</font></b>".format(
                    self.get_status_color_from_status(job_status),
                    job_status.upper()
                )
                section_title_label = (
                    "<h3>"
                    "<font color={}>{}</font> "
                    "<font color = {}>{}</font>"
                    "</h3>"
                ).format(
                    color.INFO_COLOR,
                    asset_name,
                    color.WARNING_COLOR,
                    task
                )

                job_title_label = sanity_check_name
                self.root().session().publish(job=json.dumps(dict(
                    user=getpass.getuser(),
                    type=job_status,
                    namespace="kabaret.smks_studio.%s" % self.__class__.__name__,
                    section=section_title_label,
                    title=job_title_label,
                    status=status_label,
                    message=message,
                    date=date,
                    details="See {} for more information".format(self.get_log_filename()),
                    origin_pid=self.origin_pid.get()
                )))

        self._parent.touch()


class SanityChecksJob(MayaLocalJob):

    entity = flow.Parent(2)
    tasks = flow.Param([], SanityCheckBatchTaskChoice)

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.sanity_checks_results = {}

    def run_job(self, worker):

        worker.set_log_filename(self.get_log_filename())
        sanity_checks_results = {}
        worker.set_progress(5, 10, "Executing Shading Sanity Checks")
        for task_name in self.tasks.get():
            task_type = self.entity.available_task_types()[task_name]
            sanity_check_results = self.entity.execute_sanity_checks_for_task(task_type)
            worker.set_progress(10, 10, "Done")
            for sanity_check_name, sanity_check_result in sanity_check_results.items():
                state = sanity_check_result.state
                message = sanity_check_result.message
                found_items = sanity_check_result.found_items
                worker.log_debug("{} {} {} {}".format(sanity_check_name, state, message, found_items))
                sanity_checks_results[sanity_check_name] = {
                    "task": task_name,
                    "state": state,
                    "message": message,
                    "found_items": found_items,
                }
        self.sanity_checks_results = sanity_checks_results

    def get_log_filename(self, new_log=False):

        if not new_log and self.log_filename.get():
            return self.log_filename.get()

        parent_path = self.entity.path()
        # use leading '.' to avoid versioning
        log_path = os.path.abspath(parent_path + "/.log_files/." + self.name() + ".log")
        i = 0
        while os.path.isfile(log_path):
            # use leading '.' to avoid versioning
            log_path = os.path.abspath(parent_path + "/.log_files/." + self.name() + "__%d.log" % i)
            i = i + 1
        self.log_filename.set(log_path)
        return log_path

    def final(self):
        date = datetime.datetime.fromtimestamp(self.timestamp.get()).strftime('%Hh%M')

        for sanity_check_name, sanity_check_result in self.sanity_checks_results.items():
            state = sanity_check_result.get("state")
            job_status = self.get_job_status_from_check_state(state)

            status_label = "<b><font color={}>{}</font></b>".format(
                self.get_status_color_from_status(job_status),
                job_status.upper()
            )

            message = sanity_check_result.get("message")
            task = sanity_check_result.get("task")
            section_title_label = (
                "<h3>"
                "<font color={}>{}</font> "
                "<font color = {}>{}</font>"
                "</h3>"
            ).format(
                color.INFO_COLOR,
                self.entity.name(),
                color.WARNING_COLOR,
                task
            )

            job_title_label = sanity_check_name
            self.root().session().publish(job=json.dumps(dict(
                user=getpass.getuser(),
                type=job_status,
                namespace="kabaret.smks_studio.%s" % self.__class__.__name__,
                section=section_title_label,
                title=job_title_label,
                status=status_label,
                message=message,
                date=date,
                details="See {} for more information".format(self.get_log_filename()),
                origin_pid=self.origin_pid.get()
            )))

        self._parent.touch()


class SanityChecksBatchAssetAction(SmksAction):

    ICON = "report"
    _parent = flow.Parent()
    tasks = flow.Param([], SanityCheckBatchTaskChoice)

    def needs_dialog(self):
        return True

    def run(self, button):

        if button == self.CANCEL:
            return

        job = self._parent.create_job()
        job.tasks.set(self.tasks.get())
        job.submit()


class SanityChecksJobs(SingleRunningJobs):

    sanity_check_batch_action = flow.Child(SanityChecksBatchAssetAction).ui(
        label="Sanity Check Batch",
        hidden=True
    )

    @classmethod
    def mapped_type(cls):
        return SanityChecksJob





class GenerateAssetAction(SmksAction):
    ICON = "factory"
    _asset = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if button == self.CANCEL:
            return

        for task_type in [RigTask, MayaShadingTask]:
            task = self._asset.get_task_of_type(task_type, create=True)
            work = task.get_default_work(create=True)
            work.initialize(
                force=True, do_publish=True, make_prod_ready=True
            )

class ModifyTags(flow.Action):
    ICON = 'import_into_lib'
    asset = flow.Parent()

    def needs_dialog(self):
        return False
    
    def run(self, button):
        from smks_studio.gui.tags import TagsDialog
        self.dialog = TagsDialog(self.asset, parent=self.root().session().main_window_manager.main_window)
        self.dialog.show()


class Asset(EntityWithCastingAndMontage):
    """
    Asset Object

    You create a task of these types:
     * :py:class:`smks_studio.flow.burrow.project.asset.rig.RigTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.mod.ModTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.rig.FacialTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.surfacing.TexturingTask`
    """

    ICON = "asset"

    TASKS_ORDER = {
        ModTask: 20,
        RigTask: 30,
        FacialTask: 31,
        TexturingTask: 40,
        GroomAssetTask: 42,
        MayaShadingTask: 45,
    }
    TASK_TYPES_NAMES = [
        RigTask.TYPENAME,
        ModTask.TYPENAME,
        FacialTask.TYPENAME,
        TexturingTask.TYPENAME,
        GroomAssetTask.TYPENAME,
        MayaShadingTask.TYPENAME,
    ]
    AVAILABLE_TASK_TYPES = {
            RigTask.TYPENAME: RigTask,
            ModTask.TYPENAME: ModTask,
            FacialTask.TYPENAME: FacialTask,
            TexturingTask.TYPENAME: TexturingTask,
            GroomAssetTask.TYPENAME: GroomAssetTask,
            MayaShadingTask.TYPENAME: MayaShadingTask,
        }

    PREDEFINED_TASKS = ["Actors"]

    ASSET_TYPE = 'Asset'
    ASSET_SHORT_TYPE = ''
    FOLDER = 'ASSETS'
    TYPENAME = ASSET_TYPE

    _assets = flow.Parent()

    assigned = copy_child(Entity.assigned, AssetAssignedUser)
    source_name = flow.Param('').ui(hidden=True)
    ingest = flow.Child(IngestAction).ui(hidden=True)
    status = flow.Param("").ui(hidden=True)
    pack = flow.Param("").ui(hidden=True)
    role = flow.Param("", AssetRoleValue).ui(hidden=True)  # type: AssetRoleValue
    tags = flow.Param("").ui(editable=False).ui(hidden=True)
    add_tags = flow.Child(ModifyTags).ui(label="Modify Tags", hidden=True)

    sources = flow.Child(AssetSourcesFolder)
    montage = flow.Child(AssetMontage).ui(hidden=True)
    casting = flow.Child(Casting).ui(show_filter=True)

    with flow.group("Related Assets, Sets, Shots and Sequences"):
        cast_in_assets = flow.Child(CastInAssets).ui(show_filter=True, label="Assets")
        cast_in_sets = flow.Child(CastInSets).ui(show_filter=True, label="Sets")
        cast_in_shots = flow.Child(CastInShots).ui(show_filter=True, label="Shots")
        cast_in_sequences = flow.Child(CastInSequences).ui(show_filter=True, label="Sequences")

    tasks = flow.Child(AssetTasks).ui(inline_view=True, default_height=100, expanded=True)  # type: AssetTasks

    change_pack_action = flow.Child(ChangePack).ui(
        label="Change Pack",
        hidden=True
    )
    connect_to_prod_tracker_action = flow.Child(ConnectToProdTrackerAction).ui(hidden=True)
    open_mod = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Mod")
    open_texturing = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Texturing")
    open_shading = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Shading")
    open_rig = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Rig")
    sanity_checks_jobs = flow.Child(SanityChecksJobs)

    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenAssetProdTracker)
        _sync_from_prod_tracker = flow.Child(UpdateFromProdTracker)

    with flow.group("Tech"):
        change_type = flow.Child(ChangeAssetTypeAction).ui(hidden=True)

    def __init__(self, parent, name):
        super(Asset, self).__init__(parent, name)
        self.pack.set_default_value("")

        try:
            self.tasks.get_mapped("Product_Creation")
        except flow.MappedNameError:
            pass
        else:
            self.tasks.remove("Product_Creation")

        # Backwards compatibility for tags str -> list
        if self.get_tags() and isinstance(self.get_tags(), str):
            self.set_tags([tag for tag in self.get_tags().split(",")])

    def get_casting(self):
        return self.casting
    
    def set_tags(self, tags):
        self.tags.set(tags)
        self._assets.touch()

    def get_tags(self):
        return self.tags.get()

    def change_pack(self, pack_name):
        project = self.root().project()
        self.pack.set(pack_name)
        if self.is_connected():
            prod_tracker = project.production_tracker_client()
            if pack_name == project.name():
                pack_name = ""
            prod_tracker.change_pack(self.name(), pack_name)

    def connect_to_prod_tracker(self, update_children=True):
        """
        Connects the asset to prod tracker
        :param bool update_children: If True, also updates the tasks of the asset
        """
        project = self.root().project()
        prod_tracker = self.root().project().production_tracker_client()
        asset_types = project.admin.asset_types
        prod_tracker_task_types = {
            PropTask.TYPENAME: asset_types.prop.get(),
            MattePaintingTask.TYPENAME: asset_types.matte_painting.get(),
            CharTask.TYPENAME: asset_types.character.get(),
            CameraAsset.TYPENAME: asset_types.camera.get(),
            FXAssetTask.TYPENAME: asset_types.fx.get()}

        asset_type_name = self.TYPENAME
        prod_tracker_asset_type_name = prod_tracker_task_types[asset_type_name]

        asset = prod_tracker.ensure_asset_exists(self.name(), prod_tracker_asset_type_name,
                                                 episode_name=self.pack.get() or None)
        self.set_prod_tracker_id(asset["id"])
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        logger.debug("Successfully connected asset '{}' to prod tracker".format(self.name()))
        if update_children:
            # Also connect all tasks of asset
            for task in self.tasks.mapped_items():
                task.connect_to_prod_tracker()

        self.touch()

    def get_child_relative_oid(self, relation):
        task = None  # type: None|AssetProductTask
        if relation is Asset.open_mod:
            task = self.get_task_of_type(task_type=ModTask)
        elif relation is Asset.open_texturing:
            task = self.get_task_of_type(task_type=TexturingTask)
        elif relation is Asset.open_rig:
            task = self.get_task_of_type(task_type=RigTask)
        elif relation is Asset.open_shading:
            task = self.get_task_of_type(task_type=MayaShadingTask)

        if not task:
            # Beware of returning Super if there are get_child_relative_oid in a parent
            return None
        relative = None
        try:
            if task.default_work():
                relative = task.open_work
            else:
                pass
                # Todo :Add work
        except AttributeError:
            pass
        return relative.oid() if relative else None

    def get_task_order(self, task):
        return self.TASKS_ORDER.get(task.__class__, 50)

    def get_bifrost_actor_set_name(self):
        from smks_studio.flow.burrow.project.asset.shading import MayaBifrostActor
        return MayaBifrostActor.SET_NAME

    def get_render_actor_set_name(self):
        from smks_studio.flow.burrow.project.asset.shading import MayaRenderActor
        return MayaRenderActor.SET_NAME

    def get_bake_output_set_name(self):
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        return MayaAlembicBaked.SET_NAME

    def get_groom_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.groom import MayaGroomAssetAlembic
        return MayaGroomAssetAlembic.SET_NAME

    def get_gpu_controller_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor
        return MayaGPUActor.CONTROLLER_SET_NAME

    def get_bksn_set_name(self):
        return "BKSN"

    def get_mod_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        return MayaModAlembic.SET_NAME

    def get_mod_facial_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembicFacial
        return MayaModAlembicFacial.SET_NAME

    def get_substance_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaSmoothedModFBX
        return MayaSmoothedModFBX.SET_NAME

    def get_posing_output_set_name(self):
        from .shared import MayaPosingOutputAlembic
        return MayaPosingOutputAlembic.SET_NAME

    def get_additional_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic
        return MayaAdditionalOutputAlembic.SET_NAME

    def casting_modified(self, items, type):
        """
        listener of casting modification
        """
        pass

    def reset_tasks_types(self):
        for name in self.tasks.mapped_names():
            type = self.AVAILABLE_TASK_TYPES.get(name, AssetProductTask)
            self.tasks.change_type(name, type)

    def path_dirname(self):
        return os.path.join(super(Asset, self).path_dirname(), self.FOLDER)

    def available_task_types(self):
        return self.AVAILABLE_TASK_TYPES

    def get_task_type_priority(self):
        pass

    def files_prefix(self):
        return '{}_{}_{}'.format(self.root().project().name(), self.ASSET_SHORT_TYPE, self.name())

    def update_from_prod_tracker(self):
        """
        Update the asset from the current production tracker
        """
        from smks_studio.flow.common.prod_trackers import InvalidIDError

        task_id = self._prod_tracker_id.get()
        prod_tracker = self.root().project().production_tracker_client()
        if not task_id:
            try:
                task_id = prod_tracker.find_asset_id(self.name())
            except:
                raise RuntimeError("Cannot find this asset in prod tracker: %s" % self.name())
            self._prod_tracker_id.set(task_id)
        try:
            prod_tracker.get_asset_tasks(task_id)
        except InvalidIDError:
            task_id = 0

        if not task_id:
            try:
                task_id = prod_tracker.find_asset_id(self.name())
            except Exception:
                pass
            else:
                self._prod_tracker_id.set(task_id)
        super(Asset, self).update_from_prod_tracker()
        self.clean_tasks()

    def clean_tasks(self):
        self.reset_tasks_types()
        self.tasks.reset_task_order()
        for name in self.tasks.mapped_names():
            type = self.tasks.get_mapped_type(name)
            if type is AssetProductTask or not issubclass(type, AssetProductTask):
                self.tasks.remove(name)

    def update_casting_from_prod_tracker(self):
        from smks_studio.flow.common.prod_trackers import InvalidIDError

        try:
            prod_tracker = self.root().project().production_tracker_client()
        except Exception:
            return
        logger = logging.getLogger("kabaret.smks_studio.burrow")

        id = self._prod_tracker_id.get()

        if not id:
            id = prod_tracker.find_asset_id(self.name())
            if not id:
                logger.error("Cannot find this asset in prod tracker")
                return
            self._prod_tracker_id.set(id)

        try:
            casting = prod_tracker.get_asset_casting(id)
        except InvalidIDError:
            self._prod_tracker_id.set(0)
            return

        if casting:
            current_casting = dict()
            for item in self.casting.mapped_items():
                asset_name = item.asset.get().name()
                if asset_name not in current_casting:
                    current_casting[asset_name] = 0
                current_casting[asset_name] += 1

            for asset_name, asset_id in casting:
                if not current_casting.get(asset_name):
                    try:
                        asset = self.root().project().assets.get_mapped(asset_name)
                    except flow.MappedNameError:
                        logger.warning("Cannot find asset %s" % asset_name)
                    else:
                        self.casting.add_asset(asset)
                else:
                    current_casting[asset_name] -= 1
        for item in list(self.casting.mapped_items()):
            if not item.casted.get():
                self.casting.remove(item.name())
            else:
                item.import_sub_casting(only_missing=True)

    def get_maya_settings_dict(self):
        return self.get_settings().get_maya_settings_dict()

    def get_settings(self):
        return self._assets.get_settings()

    def get_settings_dict(self):
        return self._assets.get_settings().as_dict()

    def get_turn_frames_count(self):
        """Return the turn total duration based on asset type"""
        settings = self.role.get_role_settings()
        return settings.turn_frames_count.get()

    def get_render_actor(self):
        shading_task = self.get_task_of_type(MayaShadingTask, create=True)
        return shading_task.get_product_of_type(MayaRenderActor, create=True)

    def get_proxy_actor(self):
        shading_task = self.get_task_of_type(MayaShadingTask, create=True)
        return shading_task.get_product_of_type(MayaProxyActor, create=True)

    def get_anim_actor(self):
        rig_task = self.get_task_of_type(RigTask)
        return rig_task.get_product_of_type(MayaAnimActor, create=True)

    def get_gpu_actor(self):
        rig_task = self.get_task_of_type(RigTask)
        return rig_task.get_product_of_type(MayaGPUActor, create=True)

    def get_mod_output(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        mod_task = self.get_task_of_type(ModTask)
        return mod_task.get_product_of_type(MayaModAlembic)

    def get_render_shader(self):
        from smks_studio.flow.burrow.project.asset.shading import MayaRenderShader
        shading_task = self.get_task_of_type(MayaShadingTask, create=True)
        return shading_task.get_product_of_type(MayaRenderShader, create=True)

    def get_thumbnail_path(self):
        tasks = self.get_tasks().mapped_items()
        sorted_tasks = sorted(tasks, key=lambda task: self.TASKS_ORDER.get(type(task)) or 0, reverse=True)

        for task in sorted_tasks:
            thumbnail_path = task.get_thumbnail_path()
            if not thumbnail_path:
                continue
            return thumbnail_path

    def unit_test(self):
        mod_task = self.get_task_of_type(task_type=ModTask, create=True)
        mod_task.unit_test()
        rig_task = self.get_task_of_type(task_type=RigTask, create=True)
        rig_task.unit_test()
        shading_task = self.get_task_of_type(task_type=MayaShadingTask, create=True)
        shading_task.unit_test()

    def execute_sanity_checks_for_task(self, task_type):
        """
        Opens the default work for the given task type, and
        executes all sanity checks for this task
        Args:
            task_type (AssetProductTask): Task type

        Returns: {str: SanityCheckResults}: Dict of sanity check results, with sanity check name as key
        """
        from smks_studio.flow.burrow.project.asset.mod import ModTask
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        # First we check if a task and a work exist
        # If not, we generate sanity checks results with a sanity check name of "All sanity checks"
        # with a state of State.ERROR, as no sanity check can run if they don't exist.

        sanity_check_names = ["All sanity checks"]
        task = self.get_task_of_type(task_type)
        if not task:
            state = State.ERROR
            message = "No {} task found".format(task_type.TYPENAME)
            return Asset.generate_sanity_check_results(sanity_check_names, state, message, [])

        work = task.get_default_work()
        if not work:
            state = State.ERROR
            message = "No {} work found".format(task.TYPENAME)
            return Asset.generate_sanity_check_results(sanity_check_names, state, message, [])

        sanity_checks = work.get_sanity_checks()
        sanity_check_names = [sanity_check.name for sanity_check in sanity_checks]
        try:
            maya_utils.open_scene(work.get_direct_read_path())
        except RuntimeError as e:
            state = State.ERROR
            message = e
            return Asset.generate_sanity_check_results(sanity_check_names, state, str(message), [])

        return Asset.execute_sanity_checks(work, task)

    @staticmethod
    def execute_sanity_checks(work, task):
        """
        Must be in maya to use this function
        Executes all sanity checks for the given work and task
        Args:
            work (smks_studio.flow.supa_nexus.dpa.file.work_file.BaseWork): Work where the sanity checks are executed
            task (AssetProductTask): Task containing the work

        Returns: {str: smks_studio.flow.burrow.sanity_check.sanity_check_model.SanityCheckResult}: Dict with all sanity checks results, with sanity check names as key

        """
        sanity_check_results = {}
        sanity_check_data = resources.get("json", "sanity_check")
        sanity_check_model = SanityCheckModel(work=work, task=task)
        sanity_check_model.load(sanity_check_data)
        sanity_check_model.run()
        for category in sanity_check_model.categories:
            for sanity_check in category.all_sanity:
                sanity_check_results[sanity_check.name] = sanity_check.result

        return sanity_check_results

    @staticmethod
    def generate_sanity_check_results(sanity_check_names, state, message, items):
        """
        Generates a dict representing sanity check results with given info

        Args:
            sanity_check_names (list[str]): name of sanity checks
            state (State): State result of the sanity check
            message (str): message displayed for sanity checks
            items (list[str]): name of items that did not pass sanity checks

        Returns: dict of sanity check results, with sanity check name as key

        Type: dict{str: SanityCheckResult}
        """
        sanity_check_results = {}
        for sanity_check_name in sanity_check_names:
            sanity_check_results[sanity_check_name] = SanityCheckResult(
                state,
                message,
                items
            )
        return sanity_check_results


class PropTask(Asset):
    ICON = "prop"

    ASSET_TYPE = 'Prop'
    ASSET_SHORT_TYPE = 'PR'
    FOLDER = 'PROPS'
    LONG_TYPE = ASSET_TYPE

    TYPENAME = ASSET_TYPE


class MattePaintingTask(Asset):
    ICON = "prop"

    ASSET_TYPE = 'Matte Painting'
    ASSET_SHORT_TYPE = 'MT'
    FOLDER = 'Matte_Painting'
    LONG_TYPE = ASSET_TYPE

    TYPENAME = ASSET_TYPE


class FXAssetTask(Asset):
    ICON = "fx"

    ASSET_TYPE = 'FX Asset'
    ASSET_SHORT_TYPE = 'FX'
    FOLDER = 'FX_Assets'
    LONG_TYPE = ASSET_TYPE

    TYPENAME = ASSET_TYPE


class CharTask(Asset):
    ICON = "actor"

    ASSET_TYPE = 'Char'
    ASSET_SHORT_TYPE = 'CH'
    FOLDER = 'CHARS'
    LONG_TYPE = 'Character'

    TYPENAME = ASSET_TYPE


class SetTask(Asset):
    ICON = "set"

    ASSET_TYPE = 'Set'
    ASSET_SHORT_TYPE = 'ST'
    FOLDER = 'SETS'
    LONG_TYPE = 'Sets'

    TYPENAME = ASSET_TYPE
#
#     def casting_modified(self, items, type):
#         refs = self._mng.refs()
#         session = self.root().session()
#         to_remove = []
#         logger = logging.getLogger("kabaret.smks_studio.casting")
#         for oid in refs:
#             try:
#                 parent_oid = session.cmds.Flow.get_parent_oid(oid)
#             except:
#                 to_remove.append(oid)
#             else:
#                 i = 0
#                 while i < 3:
#                     try:
#                         session.cmds.Flow.call(parent_oid, "sub_casting_modified", [items, type], dict())
#                     except Exception as e:
#                         logger.debug("Cannot update %s %s" % (oid, e))
#                         parent_oid = session.cmds.Flow.get_parent_oid(parent_oid)
#                         i += 1
#                     else:
#                         break


class CameraAsset(Asset):
    ICON = "camera"
    ASSET_TYPE = 'Cam'
    ASSET_SHORT_TYPE = 'CM'
    FOLDER = 'CAMS'
    LONG_TYPE = 'Camera'

    TYPENAME = ASSET_TYPE

    make_cam_jobs = flow.Child(MakeCameraJobs).ui(hidden=True)
    make_cam_action = flow.Child(SubmitMakeCameraJob).ui(label="Initialize Camera")
    cam_object_name = flow.Param("")

    def generate_maya_cam(self):
        init_job = self.make_cam_jobs.create_job(force=True)
        init_job.submit()
        return init_job

    def get_maya_cam_actor(self):
        return self.get_task_of_type(RigTask, create=True).get_product_of_type(MayaAnimActor, create=True)


class GlobalSettings(SmksObject):
    ICON = "settings"

    auto_make_actor_prod_ready = flow.Param(True).ui(editor="bool")

    def reset(self):
        self.auto_make_actor_prod_ready.set(True)

    def as_dict(self):
        ret = dict(
            auto_make_prod_ready=self.auto_make_actor_prod_ready.get(),
        )
        return ret

    def set_settings(self, settings):
        self.auto_make_actor_prod_ready.set(settings.auto_make_actor_prod_ready.get())


class AssetsSettings(Settings):
    global_settings = flow.Child(GlobalSettings).ui(label="Global")
    display_limits = flow.Param(30)

    def set_settings(self, settings):
        super(AssetsSettings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)

    def as_dict(self):
        result_dict = self.root().project().settings.as_dict()
        result_dict.update(super(AssetsSettings, self).as_dict())
        result_dict.update(self.global_settings.as_dict())
        return result_dict


class GoToSettings(SmksAction):
    # Todo: Maybe hiding it for Artists
    _assets = flow.Parent()
    ICON = "settings"

    USER_RESTRICTION = UserType.LEAD_ARTIST

    def run(self, button):
        return self.get_result(goto=self._assets.settings.oid())

    def needs_dialog(self):
        return False


class SyncFromProdTracker(ProdTrackerAction):
    """
    Synchronize all the asset from the production tracker
    """
    _assets = flow.Parent()  # type: Assets
    _running = flow.Param()
    only_missing = flow.BoolParam(True)

    USER_RESTRICTION = UserType.SUP
    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"
    FORCE = "Force Synchro"

    PROD_TRACKER_ASSET_TYPES = {
        "Props": PropTask,
        "Matte Painting": MattePaintingTask,
        "FX Assets": FXAssetTask,
        "Chars": CharTask,
        "Characters": CharTask,
        "Cams": CameraAsset,
    }

    def __init__(self, parent, name):
        super(SyncFromProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def get_buttons(self):
        if self._running.get():
            self.set_warning_message("Synchronizing is currently running by %s" % self._running.get())
            return [self.CANCEL, self.FORCE]
        return super(SyncFromProdTracker, self).get_buttons()

    def synchronize_from_prod_tracker(self):
        import time

        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger('kabaret.smks_studio.prod_tracker')
        self._running.set(self.root().session().cmds.Flow.current_user()["account_name"])

        prod_tracker_assets = prod_tracker.get_assets()

        max = float(len(prod_tracker_assets))
        for i, asset in enumerate(prod_tracker_assets):
            if i % 20 == 0:
                self._assets.touch()
                time.sleep(1)

            name = asset['name']
            logger.info("Synchronizing from prod tracker %r \nprogress:%s" % (name, 100 * (i + 1) / max))
            try:
                if not self._assets.has_mapped_name(name):
                    continue

                asset_object = self._assets.get_mapped(name)
                asset_object._prod_tracker_id.set(asset['id'])

                asset_object.update_from_prod_tracker()
                asset_object.assigned.update_from_prod_tracker()
            except Exception as err:
                logger.warning("Cannot synchronize %s: %s" % (name, err))

        for asset in self._assets.mapped_items():
            asset.clean_tasks()

        logger.info("Synchronizing Ended !")

        self._running.set("")
        self._assets.touch()

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return

        self._sync_process = threading.Thread(
            target=self.synchronize_from_prod_tracker,
        )
        self._sync_process.start()

    def _fill_ui(self, ui):
        super(SyncFromProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON


class AssetsChoices(SmksMultiChoice):
    _assets = flow.Parent(2)

    def unfiltered_choices(self):
        return self._assets.mapped_names()


class AddAsset(AddTask):
    ICON = 'add'
    _assets = flow.Parent()
    packs = flow.Param("", PackValue).ui(tooltip="Define specific pack for this asset, \n"
                                                "for now, existing packs corresponds to movies,\n"
                                                "set it to the name of the project if you don't want "
                                                "to assign it to a specific pack")
    roles = indexed_relation(flow.Param("", AssetRoleValue), 4).ui(
        tooltip=AssetsSettings.__doc__
    )

    def needs_dialog(self):
        return False

    def create_new_asset(self):
        asset_name = self.name.text()
        if not asset_name:
            asset_name = self.asset_type.currentText()

        if self._assets.has_mapped_name(self.name.text()):
            self.set_warning_message("%r already exists" % self.name.text())
            return None

        asset = self._assets.add(asset_name, self._assets.available_task_types().get(self.asset_type.currentText()))
        asset.role.set(self.role.currentText())
        asset.set_tags(self.tags_edit.get_tags())
        asset.ensure_path_exists()
        self._assets.touch()
        if self.prod_tracker.isChecked():
            self._connect_task_to_prod_tracker(asset)

    def create_new_asset_and_close(self):
        self.create_new_asset()
        self.close()

    def close(self):
        self.dialog.close()

    def get_label(self):
        return "asset"

    def _add_task(self, connect_to_prod_tracker=False):
        asset = super(AddAsset, self)._add_task(connect_to_prod_tracker)
        if asset is not None:
            asset.role.set(self.role.currentText())
            asset.set_tags(self.tags_edit.get_tags())
        return asset

    def _connect_task_to_prod_tracker(self, asset):
        super(AddAsset, self)._connect_task_to_prod_tracker(asset)
        asset.change_pack(self.pack.currentText())

    def get_buttons(self):
        self.message.set("Add an asset (separate with spaces to add several assets):")
        return [self.CANCEL, self.OK, self.OK_N_CONTINUE]

    def build_add_asset_dialog(self):
        from qtpy import QtWidgets
        from smks_studio.gui.tags import TagsEdit

        self.dialog = QtWidgets.QDialog(self.root().session().main_window_manager.main_window)

        main_layout = QtWidgets.QVBoxLayout(self.dialog)
        param_layout = QtWidgets.QGridLayout()
        button_layout = QtWidgets.QHBoxLayout()

        main_layout.addWidget(QtWidgets.QLabel("Add an asset (separate with spaces to add several assets):", self.dialog))
        asset_type_label = QtWidgets.QLabel("Asset Type", self.dialog)
        param_layout.addWidget(asset_type_label, 0,0)
        self.asset_type = QtWidgets.QComboBox(self.dialog)
        self.asset_type.addItems(self.task_type.choices())
        param_layout.addWidget(self.asset_type, 0,3)

        role_label = QtWidgets.QLabel("Role", self.dialog)
        param_layout.addWidget(role_label, 1,0)
        self.role = QtWidgets.QComboBox(self.dialog)
        self.role.addItems(self.roles.choices())
        param_layout.addWidget(self.role, 1,3)

        asset_name_label = QtWidgets.QLabel("Asset Name", self.dialog)
        param_layout.addWidget(asset_name_label, 2,0)
        self.name = QtWidgets.QLineEdit(self.dialog)
        param_layout.addWidget(self.name, 2,3)

        tags_label = QtWidgets.QLabel("Tags", self.dialog)
        param_layout.addWidget(tags_label, 3,0)
        self.tags_edit = TagsEdit(self.dialog)
        self.tags_edit.set_existing_asset_tags([])
        self.tags_edit.set_existing_global_tags(self._assets.get_global_tags())
        param_layout.addWidget(self.tags_edit, 3,3)

        pack_label = QtWidgets.QLabel("Pack", self.dialog)
        param_layout.addWidget(pack_label, 4,0)
        self.pack = QtWidgets.QComboBox(self.dialog)
        self.pack.addItems(self.packs.choices())
        param_layout.addWidget(self.pack, 4,3)

        prod_tracker_label = QtWidgets.QLabel("Connect To Prod Tracker", self.dialog)
        param_layout.addWidget(prod_tracker_label, 5,0)
        self.prod_tracker = QtWidgets.QCheckBox(self.dialog)
        param_layout.addWidget(self.prod_tracker, 5,3)

        main_layout.insertLayout(1, param_layout)
        cancel_button = QtWidgets.QPushButton("Cancel", self.dialog)
        cancel_button.clicked.connect(self.close)
        button_layout.addWidget(cancel_button)

        add_button = QtWidgets.QPushButton("Add", self.dialog)
        add_button.setStyleSheet("background-color: rgb(105,170,120); color: white")
        add_button.clicked.connect(self.create_new_asset_and_close)
        button_layout.addWidget(add_button)

        add_continue_button = QtWidgets.QPushButton("Add And Keep Going", self.dialog)
        add_continue_button.setStyleSheet("background-color: rgb(105,170,120); color: white")
        add_continue_button.clicked.connect(self.create_new_asset)
        button_layout.addWidget(add_continue_button)
        main_layout.insertLayout(2, button_layout)
    
    def run(self, button):
        self.build_add_asset_dialog()
        self.dialog.show()


class MultiSanityChecksBatchAction(SmksAction):
    ICON = "report"
    _project = flow.Parent(2)
    tasks = flow.Param([], SanityCheckBatchTaskChoice)

    def run(self, button):

        if button == self.CANCEL:
            return
        sanity_checks_batch_jobs = self._project.sanity_checks_batch_jobs
        job = sanity_checks_batch_jobs.create_job()
        job.tasks.set(self.tasks.get())
        job.submit()

    def needs_dialog(self):
        return True


class Assets(Tasks):
    ICON = 'bank'
    TYPENAME = "Bank Production"

    AVAILABLE_ASSET_TYPES = {
        PropTask.TYPENAME: PropTask,
        MattePaintingTask.TYPENAME: MattePaintingTask,
        CharTask.TYPENAME: CharTask,
        CameraAsset.TYPENAME: CameraAsset,
        FXAssetTask.TYPENAME: FXAssetTask
    }
    settings = flow.Child(AssetsSettings)  # type: AssetsSettings
    default_cam = SmksConnection(CameraAsset)

    # add_task variable overrides that of the parent and avoids duplicate button in UI
    add_task = None
    add_asset = flow.Child(AddAsset).ui(label="Add Asset")

    edit_settings = flow.Child(GoToSettings)
    sync_from_prod_tracker = flow.Child(SyncFromProdTracker).ui(label="Synchronize From Prod Tracker")
    sanity_check_batch = flow.Child(MultiSanityChecksBatchAction)
    _prod_tracker_id = flow.Param()

    def get_global_tags(self):
        global_tags = set()
        for asset in self.mapped_items():
            for tag in asset.get_tags():
                global_tags.add(tag)
        return list(global_tags)

    def columns(self):
        columns = super(Assets, self).columns()
        columns.insert(2, "Role")
        columns.extend(["Compound", "Pack", "Connected", "Tags"])
        return columns

    def _fill_row_cells(self, row, task):
        from smks_studio.utils import color
        super(Assets, self)._fill_row_cells(row, task)
        if task.is_connected():
            connected_message = "<font color={}>Yes<font/>".format(color.VALID_COLOR)
        else:
            connected_message = "<font color={}>No<font/>".format(color.SECONDARY_COLOR)

        compound_message = "Yes" if len(task.casting.mapped_items()) > 1 else "No"

        row["Pack"] = task.pack.get()
        row["Compound"] = compound_message
        row["Connected"] = connected_message
        row["Role"] = task.role.get()
        row["Tags"] = task.get_tags()

    def mapped_type(cls):
        return Asset

    def _filter_item(self, item_name, filters, extra_filters):
        for filter in filters:
            if 'type:' in filter:
                requested_type = filter.split('type:')[-1].lower()
                item = self.get_mapped(item_name)
                type = item.TYPENAME.lower()
                if requested_type in type:
                    return item
                else:
                    return None
        return super(Assets, self)._filter_item(item_name, filters, extra_filters)

    def _fill_row_style(self, style, task, row):

        style["Title_icon"] = ("icons.flow", task.ICON)

    def available_task_types(self):
        return self.AVAILABLE_ASSET_TYPES

    def get_default_cam(self, create=True):
        """
        Gets the default asset camera (first CameraAsset found in the bank if not defined)
        and creates a Camera Asset named "Camera" if the 'create' option is True.
        :param create: Option that creates the camera if it doesn't exists
        :return: Camera asset
        :rtype: CameraAsset
        """
        from .rig import MayaAnimActor
        cam = self.default_cam.get()
        if not cam:
            for asset in self.mapped_items():
                if isinstance(asset, CameraAsset):
                    self.default_cam.set(asset)
                    cam = asset
                    break
            if not cam:
                cam = self.add("Camera", CameraAsset)
        if create:
            rig_task = cam.get_task_of_type(RigTask)
            if rig_task:
                product = rig_task.get_product_of_type(MayaAnimActor)
                if not product or not os.path.exists(product.path()):
                    cam.generate_maya_cam()
        return cam

    def get_settings(self):
        return self.settings

    def _fill_ui(self, ui):
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if not ui.get('page_size'):
            ui["page_size"] = self.settings.display_limits.get()
        #   Was useful to expend the map for specific UserType
        # if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
        #    ui['expanded'] = True
        #    return
        # asset_departments = (UserDepartments.MOD, UserDepartments.SHADING, UserDepartments.SETUP)
        # ui['expanded'] = any(dpt in current_user['departments'] for dpt in asset_departments)

    def object_from_path(self, path):
        from kabaret import flow

        self_path = os.path.realpath(self.path())

        if self_path in path:
            if self_path == path:
                return self
            else:
                asset_name = path[len(self_path):]
                if asset_name.startswith(os.sep):
                    asset_name = asset_name[1:]
                asset_name = asset_name.split(os.sep, 2)[1]

                try:
                    child = self.get_mapped(asset_name)
                    result = child.object_from_path(path)
                except (AttributeError, TypeError, flow.MappedNameError):
                    pass
                else:
                    if result:
                        return result
        return None

    def unit_test(self):
        """
        Should be implemented in subclasses to check the efficiency of the object
        """
        from smks_studio.flow.burrow.project.asset.role import AssetRoleSettings
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
        logger = logging.getLogger("kabaret.smks_studio.project")
        logger.info("Creation new asset\nprogress:70")
        # init new test asset
        self.add_asset.task_type.set(PropTask.TYPENAME)
        self.add_asset.task_name.set("zzAssetDev")
        self.add_asset.role.set("primary")
        self.add_asset.connect_to_prod_tracker.set(False)
        self.add_asset.run(self.add_asset.OK)
        # add tasks to the new asset
        asset = self.get_mapped("zzAssetDev")
        asset.unit_test()
