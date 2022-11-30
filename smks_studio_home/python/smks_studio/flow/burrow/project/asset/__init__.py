"""
Asset Module
"""
import logging
import os

from kabaret import flow

from smks_kabaret import flow as smks_flow
from smks_kabaret.flow import SmksObject, SmksAction, SmksConnection, indexed_relation
from smks_kabaret.utils import copy_child
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue, ConnectToProdTrackerAction
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file import copy_folder
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_studio.flow.common.settings.project_settings import Settings
from smks_studio.flow.common.task import OpenProdTracker
from smks_studio.flow.common.task import TaskStatusValue, AssignedUser, STATUS_DONE, ChangeTaskTypeAction
from smks_studio.flow.common.task import UpdateFromProdTracker
from smks_studio.flow.common.task.tasks import AddTask, TaskName
from smks_studio.flow.common.task.tasks import Tasks, TasksGroupTask, CopyAssetsAction
from smks_studio.utils.flow_utils import ActionMirror
from .actors import ActorizationTask
from .actors import ActorizationTask
from .actors import ActorizationTask
from .asset_task import AssetProductTask
from .camera import MakeCameraJobs, SubmitMakeCameraJob
from .ingest import IngestTask
from .lookdev import BlenderLookdevTask, MayaLookdevTask
from .lookdev import LookdevTask
from .mod import ModTask
from .role import AssetRoleValue, tooltip as role_tooltip
from .setup import SetupTask, FacialTask
from .surfacing import SurfacingTask
from ..casting import Casting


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


class AssetTasks(Tasks):
    _asset = flow.Parent()

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name()
        ))

    def _filter_item(self, item_name, filters, extra_filters):
        if item_name.lower() == 'asset_status':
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
    """
    Copied from smks_studio.flow.organ.project.bank.asset.AssetSourcesFolder
    """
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
            return self._assets.add_task.pack.oid()

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return
        else:
            self._asset.change_pack(self.pack.get())
            self._asset.root().project().assets.touch()


class Asset(TasksGroupTask):
    """
    Asset Object

    You create a task of these types:
     * :py:class:`smks_studio.flow.burrow.project.asset.ingest.IngestTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.setup.SetupTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.mod.ModTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.setup.FacialTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.surfacing.SurfacingTask`
     * :py:class:`smks_studio.flow.burrow.project.asset.actors.ActorizationTask`
    """

    ICON = "asset"

    TASKS_ORDER = {
        IngestTask: 1,
        SetupTask: 50,
        FacialTask: 51,
        ModTask: 20,
        SurfacingTask: 40,
        BlenderLookdevTask: 45,
        MayaLookdevTask: 45,
        ActorizationTask: 100,
    }

    PREDEFINED_TASKS = ["Actors"]

    ASSET_TYPE = 'Asset'
    ASSET_SHORT_TYPE = ''
    FOLDER = 'ASSETS'
    TYPENAME = ASSET_TYPE

    _assets = flow.Parent()

    assigned = copy_child(TasksGroupTask.assigned, AssetAssignedUser)
    source_name = flow.Param('').ui(hidden=True)
    ingest = flow.Child(IngestAction).ui(hidden=True)
    status = flow.Param("").ui(hidden=True)
    pack = flow.Param("").ui(hidden=True)
    role = flow.Param("", AssetRoleValue).ui(tooltip=role_tooltip)

    sources = flow.Child(AssetSourcesFolder)
    casting = flow.Child(Casting).ui(show_filter=True)
    tasks = flow.Child(AssetTasks).ui(inline_view=True, default_height=130, expanded=True)

    change_pack_action = flow.Child(ChangePack).ui(label="Change Pack")
    connect_to_prod_tracker_action = flow.Child(ConnectToProdTrackerAction)
    open_mod = smks_flow.SmksRelative(default_type=flow.Action).ui(label="Open Mod")
    open_surfacing = smks_flow.SmksRelative(default_type=flow.Action).ui(label="Open Surfacing")
    open_lookdev = smks_flow.SmksRelative(default_type=flow.Action).ui(label="Open Lookdev")
    open_setup = smks_flow.SmksRelative(default_type=flow.Action).ui(label="Open Setup")

    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenAssetProdTracker)
        _sync_from_prod_tracker = flow.Child(UpdateFromProdTracker)

    with flow.group("Tech"):
        change_type = flow.Child(ChangeAssetTypeAction)

    def __init__(self, parent, name):
        super(Asset, self).__init__(parent, name)
        self.pack.set_default_value(self.root().project().name())
        settings = self.root().project().settings
        lookdev_task_type = settings.get_lookdev_task_type()

        self.task_types = {
            "Ingest": IngestTask,
            "Setup": SetupTask,
            "Mod": ModTask,
            "Facial": FacialTask,
            "Surfacing": SurfacingTask,
            "Lookdev": lookdev_task_type,
            "Actorize": ActorizationTask,
        }

        try:
            self.tasks.get_mapped("Product_Creation")
        except flow.MappedNameError:
            pass
        else:
            self.tasks.remove("Product_Creation")
        if not self.tasks.has_mapped_name(ActorizationTask.TYPENAME):
            self.get_task_of_type(ActorizationTask, create=True)

    def change_pack(self, pack_name):
        project = self.root().project()
        self.pack.set(pack_name)
        if self.is_connected():
            prod_tracker = project.production_tracker_client()
            if pack_name == project.name():
                pack_name = None
            prod_tracker.change_pack(self.name(), pack_name)

    def connect_to_prod_tracker(self):
        project = self.root().project()
        prod_tracker = self.root().project().production_tracker_client()
        asset_types = project.admin.asset_types
        prod_tracker_task_types = {PropTask.TYPENAME: asset_types.prop.get(),
                                   MattePaintingTask.TYPENAME: asset_types.matte_painting.get(),
                                   CharTask.TYPENAME: asset_types.character.get(),
                                   SetTask.TYPENAME: asset_types.set.get(),
                                   CameraAsset.TYPENAME: asset_types.camera.get()}

        asset_type_name = self.TYPENAME
        prod_tracker_asset_type_name = prod_tracker_task_types[asset_type_name]

        asset = prod_tracker.ensure_asset_exists(self.name(), prod_tracker_asset_type_name,
                                                 episode_name=self.pack.get())
        self.set_prod_tracker_id(asset["id"])
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        logger.debug("Successfully connected asset '{}' to prod tracker".format(self.name()))
        # Also connect all tasks of asset
        for task in self.tasks.mapped_items():
            task.connect_to_prod_tracker()

        self.touch()

    def get_child_relative_oid(self, relation):
        task = ""
        if relation is Asset.open_mod:
            task = self.get_task_of_type(task_type=ModTask)
        elif relation is Asset.open_surfacing:
            task = self.get_task_of_type(task_type=SurfacingTask)
        elif relation is Asset.open_setup:
            task = self.get_task_of_type(task_type=SetupTask)
        elif relation is Asset.open_lookdev:
            task = self.get_task_of_type(task_type=BlenderLookdevTask)

        if not task:
            # Beware to return Super if there are get_child_relative_oid in a parent
            return None
        relative = None
        try:
            if task.default_work():
                relative = task.default_work().edit
            else:
                pass
                # Todo :Add work
        except AttributeError:
            pass
        return relative.oid() if relative else None

    def get_task_order(self, task):
        return self.TASKS_ORDER.get(task.__class__, 50)

    def get_bksn_set_name(self):
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        return get_bksn_name(self.name())

    def casting_modified(self, items, type):
        """
        listener of casting modification
        """
        pass

    def reset_tasks_types(self):
        for name in self.tasks.mapped_names():
            type = self.task_types.get(name, AssetProductTask)
            self.tasks.change_type(name, type)

    def path_dirname(self):
        return os.path.join(super(Asset, self).path_dirname(), self.FOLDER)

    def available_task_types(self):
        return dict((task.TYPENAME, task) for task in self.task_types.values())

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
        self.reset_tasks_types()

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

    def get_turn_frames_from_role(self):
        """Return the turn duration in frames from the Asset role"""
        return getattr(self.root().project().settings.asset.roles, self.role.get()).turn_frames

    def get_turn_duration(self):
        """Return the turn total duration based on asset type"""
        project = self.root().project()
        duration_settings = project.settings.asset.turn.duration
        asset_type = self.ASSET_TYPE.lower()

        if hasattr(duration_settings, asset_type):
            return getattr(duration_settings, asset_type)

        return duration_settings.default

    def get_turn_step(self):
        return int(self.get_turn_duration().get() / self.get_turn_frames_from_role().get())

    def get_render_actor(self):
        from smks_studio.flow.burrow.project.asset.actors import MayaRenderActor
        lookdev_task = self.get_task_of_type(MayaLookdevTask, create=True)
        return lookdev_task.get_product_of_type(MayaRenderActor, create=True)


class LibraryTask(Asset):
    ICON = "prop"

    ASSET_TYPE = 'LIB'
    ASSET_SHORT_TYPE = 'LB'
    FOLDER = 'LIBS'
    LONG_TYPE = ASSET_TYPE

    TYPENAME = ASSET_TYPE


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

    def casting_modified(self, items, type):
        refs = self._mng.refs()
        session = self.root().session()
        to_remove = []
        logger = logging.getLogger("kabaret.smks_studio.casting")
        for oid in refs:
            try:
                parent_oid = session.cmds.Flow.get_parent_oid(oid)
            except:
                to_remove.append(oid)
            else:
                i = 0
                while i < 3:
                    try:
                        session.cmds.Flow.call(parent_oid, "sub_casting_modified", [items, type], dict())
                    except Exception as e:
                        logger.debug("Cannot update %s %s" % (oid, e))
                        parent_oid = session.cmds.Flow.get_parent_oid(parent_oid)
                        i += 1
                    else:
                        break


class CameraAsset(Asset):
    ASSET_TYPE = 'Cam'
    ASSET_SHORT_TYPE = 'CM'
    FOLDER = 'CAMS'
    LONG_TYPE = 'Camera'

    TYPENAME = ASSET_TYPE

    make_cam_jobs = flow.Child(MakeCameraJobs).ui(hidden=True)
    make_cam_action = flow.Child(SubmitMakeCameraJob).ui(label="Initialise Camera")
    cam_object_name = flow.Param("")

    def generate_maya_cam(self):
        init_job = self.make_cam_jobs.create_job(force=True)
        init_job.submit()
        return init_job

    def get_maya_cam_actor(self):
        from smks_studio.flow.burrow.project.asset.actors import MayaAnimActor
        return self.get_task_of_type(ActorizationTask, create=True).get_product_of_type(MayaAnimActor, create=True)


class GlobalSettings(SmksObject):
    ICON = "settings"

    auto_validate_actor = flow.Param(True).ui(editor="bool")

    def reset(self):
        self.auto_validate_actor.set(True)

    def as_dict(self):
        ret = dict(
            auto_validate_actor=self.auto_validate_actor.get(),
        )
        return ret

    def set_settings(self, settings):
        self.auto_validate_actor.set(settings.auto_validate_actor.get())


class AssetsSettings(Settings):
    global_settings = flow.Child(GlobalSettings).ui(label="Global")

    def set_settings(self, settings):
        super(AssetsSettings, self).set_settings(settings)
        self.global_settings.set_settings(settings.global_settings)

    def as_dict(self):
        result_dict = self.root().project().settings.as_dict()
        result_dict.update(super(AssetsSettings, self).as_dict())
        result_dict.update(self.global_settings.as_dict())
        return result_dict


class GoToSettings(flow.Action):
    # Todo: Maybe hiding it for Artists
    _assets = flow.Parent()

    def run(self, button):
        return self.get_result(goto=self._assets.settings.oid())

    def needs_dialog(self):
        return False


class SyncFromProdTracker(ProdTrackerAction):
    """
    Synchronize all the asset from the production tracker
    """
    _assets = flow.Parent()
    _running = flow.Param()
    only_missing = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Synchronize from production tracker:"
    OK = "Synchronize"

    PROD_TRACKER_ASSET_TYPES = {
        "Library": LibraryTask,
        "Props": PropTask,
        "Matte Painting": MattePaintingTask,
        "FX Assets": FXAssetTask,
        "Chars": CharTask,
        "Characters": CharTask,
        "Sets": SetTask,
        "Environment": SetTask,
        "Cams": CameraAsset,
    }

    def __init__(self, parent, name):
        super(SyncFromProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def get_buttons(self):
        if self._running.get():
            self.message.set("Synchronizing is currently running by %s" % self._running.get())
            return [self.CANCEL]
        return super(SyncFromProdTracker, self).get_buttons()

    def synchronize_from_prod_tracker(self, prod_tracker_assets, only_missing=True):
        import time

        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger('kabaret.smks_studio.prod_tracker')
        # self._running.set(getpass.getuser())

        max = float(len(prod_tracker_assets))
        for i, asset in enumerate(prod_tracker_assets):
            name = asset['name']
            logger.info("Synchronizing from prod tracker %r \nprogress:%s" % (name, 100 * (i + 1) / max))
            try:
                if not self._assets.has_mapped_name(name):
                    asset_object = self._assets.add(name, self.PROD_TRACKER_ASSET_TYPES[asset["type"]])
                else:
                    if only_missing:
                        continue
                    self._assets.change_type(name, self.PROD_TRACKER_ASSET_TYPES[asset["type"]])
                    asset_object = self._assets.get_mapped(name)

                asset_object._prod_tracker_id.set(asset['id'])
                if asset['data']:
                    if 'source_name' in asset['data']:
                        asset_object.source_name.set(asset['data']['source_name'])
                tasks = prod_tracker.get_asset_tasks(asset)

                for task in tasks:
                    task_name = task['type']['name']
                    if not asset_object.tasks.has_mapped_name(task_name):
                        task_object = asset_object.tasks.add(task_name,
                                                             Asset.TASK_TYPES.get(task_name, AssetProductTask))
                    else:
                        asset_object.tasks.change_type(task_name, Asset.TASK_TYPES.get(task_name, AssetProductTask))
                        task_object = asset_object.tasks.get_mapped(task_name)
                    task_object._prod_tracker_id.set(task['id'])
                    asset_object.tasks.set_mapped_score(task_name, task['type']['priority'])
                    # asset_object.tasks.set_mapped_score(task_name, task['type']['priority'])

                    task_object.assigned.update_from_prod_tracker()
                    task_object.status.set(prod_tracker.get_tracked_task(task))
                    if task_object.assigned.get():
                        task_object.assigned.get().touch()

                if i % 20 == 0:
                    self._assets.touch()
                    time.sleep(1)
                time.sleep(0.05)
                asset_object.status.update_from_prod_tracker()
                asset_object.assigned.update_from_prod_tracker()
            except Exception as err:
                logger.warning("Cannot synchronize %s: %s" % (name, err))

        # for asset in self._assets.mapped_items():
        #    asset.update_casting_from_prod_tracker()

        logger.info("Synchronizing Ended !")

        self._running.set("")
        self._assets.touch()

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return

        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker_assets = prod_tracker.get_assets()

        self._sync_process = threading.Thread(target=self.synchronize,
                                              args=[prod_tracker_assets, self.only_missing.get()])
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


class IngestAssets(SmksAction):
    _assets = flow.Parent()

    source_folder = flow.Param(r"\\192.168.1.203\ftpubisoftanima\ubisoft\From_Ubisoft\ORIGINAL_S4\assets") \
        .ui(editor="path", mode="d")
    assets = flow.Param([], AssetsChoices)

    DEFAULT_MESSAGE = "Update Asset from receptions"
    OK = 'Ingest'

    def get_ingest_folder_for_asset(self, asset):
        root_folder = self.source_folder.get()
        name = asset.source_name.get() or asset.name()
        if isinstance(asset, LibraryTask):
            source_folder = os.path.join(root_folder, PropTask.LONG_TYPE + 'S', name)
            if not os.path.exists(source_folder):
                source_folder = os.path.join(root_folder, CharTask.LONG_TYPE + 'S', name)
                if not os.path.exists(source_folder):
                    source_folder = os.path.join(root_folder, SetTask.LONG_TYPE + 'S', name)
        else:
            source_folder = os.path.join(root_folder, asset.LONG_TYPE + 'S', name)
        return source_folder

    def process(self):
        import time

        max = len(self.assets.get())
        logger = logging.getLogger("kabaret.smks_studio")

        for i, asset_name in enumerate(self.assets.get()):
            logger.info("Asset Ingesting %s %d/%d \nprogress:%s"
                        % (asset_name, i + 1, max, 100 * i / max))
            asset = self._assets.get_mapped(asset_name)
            try:
                ingest = asset.get_task("Ingest")
            except flow.MappedNameError:
                logger.debug("No Ingest Task for %s" % asset_name)
            else:
                source_folder = self.get_ingest_folder_for_asset(asset)
                ingest.ingest_folder.source_folder.set(source_folder)
                ingest.ingest_folder.run(ingest.ingest_folder.OK)
                logger.info("Asset Ingesting %s %s \nprogress:%s"
                            % (asset_name, ingest.ingest_folder.message.get(), 100 * i / max))
                time.sleep(5)
        logging.getLogger("kabaret.smks_studio").info("Asset Ingesting\nprogress:100")

    def run(self, button):
        import threading
        threading.Thread(target=self.process).start()


class MakeAnimaDelivery(CopyAssetsAction):
    _assets = flow.Parent()

    # with flow.group("Delivery options"):
    #     setup = flow.BoolParam()
    #     lookdev = flow.BoolParam()

    with flow.group("Post process"):
        validate_delivery = flow.BoolParam()

    REPORT_HEADER = ["Name", "Sequence", "Asset", "Scene Work", "Casting/Dependencies"]

    def _add_asset(self, asset, actor_task, to_copy, dependencies):
        from smks_studio.utils.file import compute_smart_path
        import logging
        import json
        from smks_studio.flow.burrow.products.asset_description.maya import MayaAssetDescription
        from smks_studio.flow.burrow.project.asset.actors import MayaActor, MayaAnimActor
        logger = logging.getLogger("kabaret.smks_studio")

        environ = dict()

        try:
            environ['PROJECT_ASSETS_PATH'] = self.root().project().get_assets_path()
            environ['PROJECT_SHOTS_PATH'] = self.root().project().get_shots_path()
        except (AttributeError, NotImplementedError):
            pass
        environ['PROJECT_PATH'] = self.root().project().path()

        asset_description = actor_task.get_product_of_type(MayaAssetDescription, create=True)
        description = asset_description.get_direct_read_path()

        asset_description.main_source.set(actor_task.get_product_of_type(MayaAnimActor))
        asset_description.generate(force=True, do_publish=True, do_validate=True).wait()

        if description and os.path.isfile(description):
            with open(description) as fp:
                description_dict = json.load(fp)
            for texture in description_dict.get('textures', []):
                texture = compute_smart_path(texture, environ)
                if os.path.exists(texture):
                    to_copy.add(texture)
                dependencies.add(texture)

        # get all pertinent files from task
        for output in actor_task.outputs.mapped_items():
            if isinstance(output, MayaActor):
                to_copy.add(output.get_direct_read_path())

    def process(self, process_assets=True):
        import shutil

        from smks_studio.utils.file import file_modification_date

        max = len(self.to_package.get()) * 10
        logger = logging.getLogger("kabaret.smks_studio")
        dst_folder = self.destination_folder.get()
        package_name = self.package_name.get()
        src_path = self.root().project().path()
        to_copy = set()

        if not os.path.isdir(dst_folder):
            os.makedirs(dst_folder)

        # Init CSV and HTML
        self.init_report(dst_folder, package_name)
        with self.open_report_table(self.REPORT_HEADER):
            # traval all assets/assets selected by the user
            copy_progress_coef = 25.0 / max
            for i, asset_name in enumerate(self.to_package.get()):
                # process the corresponding asset
                logger.info("asset copy %s %d/%d \nprogress:%s"
                            % (asset_name, i * 10 + 1, max, 10 * i * copy_progress_coef))
                asset = self._assets.get_mapped(asset_name)

                dependencies = set()
                # get camera files
                try:
                    actorize = asset.get_task("Actorize")
                except flow.MappedNameError:
                    pass
                else:
                    self._add_asset(asset, actorize, to_copy, dependencies)

        self.csv_writer.writerow([])
        result = {}
        if to_copy:
            with self.open_report_table(["Delivered Files"]):
                copy_progress_coef = 75.0 / len(to_copy)
                # copy all files
                for j, src in enumerate(sorted(to_copy)):
                    if not src:
                        continue
                    if '|' in src:
                        src, dst_basename = src.split('|')
                        if not os.path.exists(src):
                            continue
                        dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                        dst = os.path.join(os.path.dirname(dst), dst_basename)
                    else:
                        if not os.path.exists(src):
                            continue
                        dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                    result[src] = dst
                    logger.info("File Copy %s -> %s \nprogress:%s"
                                % (src, dst, 25 + j * copy_progress_coef))
                    try:
                        os.makedirs(os.path.dirname(dst))
                    except OSError:
                        pass
                    try:
                        if os.path.isfile(src):
                            if file_modification_date(dst) + 50 < file_modification_date(src):
                                shutil.copyfile(src, dst)
                        else:
                            shutil.copytree(src, dst)
                    except Exception as e:
                        print(e)
                    else:
                        self.add_report_row([dst])
        else:
            logger.warning("Nothing to copy !")

        logger.info("assets Packaging\nPost Process")

        if self.validate_delivery.get() is True:
            self.do_validate_delivery(dst_folder)
        else:
            logging.getLogger("kabaret.smks_studio").info("Not checking deliveries output.")
        self.close_report()

        logging.getLogger("kabaret.smks_studio").info("assets Packaging\nprogress:100")

    def do_validate_delivery(self, rootpath):
        # import smks_studio.flow.burrow.project.shot.delivery as delivery
        # logs = delivery.validate_delivery(rootpath)
        # TODO:
        logging.getLogger("kabaret.smks_studio").info("Validate Delivery\nNo error detected")


class OutputAssetUbiSettings(SmksObject):
    with flow.group("Actorize"):
        maya_actor_anim = flow.BoolParam(True)
        blender_actor_render_lo = flow.BoolParam(True)
        blender_actor_render_hi = flow.BoolParam(True)
        blender_actor_render_md = flow.BoolParam(True)
        maya_actor_gpu = flow.BoolParam(False)
        maya_actor_layout = flow.BoolParam(False)
    with flow.group("Lookdev"):
        blender_look_dev = flow.BoolParam(True)
        render_previews_from_kitsu = flow.BoolParam(True)
    """  Don't want to take the Surfacing task explicitly anymore
    with flow.group("Surfacing"):
        textures_folder = flow.BoolParam(True)
    """
    with flow.group("Reference"):
        reference_previews_from_kitsu = flow.BoolParam(True)


class MakeUbiDelivery(CopyAssetsAction):
    """
    Make the asset delivery for Ubisoft with the same tree structure as the current Burrow project to keep dependencies.
    The function copy to the destination the valid file
    TODO: Make a job
    """

    _assets = flow.Parent()

    get_dependencies = flow.BoolParam(True)
    check_and_remove_covid = flow.BoolParam(False)
    get_omit_or_none_asset = flow.BoolParam(False)
    get_alex_common_ressources = flow.BoolParam(False)
    affect_kitsu = flow.BoolParam(False)
    get_kitsu_already_delivered_asset = flow.BoolParam(False)
    make_json_dependencies = flow.BoolParam(False)
    output_files = flow.Child(OutputAssetUbiSettings).ui(expanded=False)

    REPORT_HEADER = ["Name", "Sequence", "Asset", "Scene Work", "Casting/Dependencies"]

    def __init__(self, parent, name):
        super(MakeUbiDelivery, self).__init__(parent, name)

    def get_different_texture_levels(self, texture_path, list_path):
        """
        Add different level of texture of a given texture path
        arg:
            texture_path (str): Path of the given texture
            list_path (set()) : Add inside the different path of other textures
        """
        if "\\hi\\" in texture_path:
            texture_path = texture_path.replace("\\hi\\", "\\lo\\")
            list_path.add(texture_path)
            texture_path = texture_path.replace("\\lo\\", "\\md\\")
            list_path.add(texture_path)
        elif "\\md\\" in texture_path:
            texture_path = texture_path.replace("\\md\\", "\\lo\\")
            list_path.add(texture_path)
            texture_path = texture_path.replace("\\lo\\", "\\hi\\")
            list_path.add(texture_path)
        elif "\\lo\\" in texture_path:
            texture_path = texture_path.replace("\\lo\\", "\\md\\")
            list_path.add(texture_path)
            texture_path = texture_path.replace("\\md\\", "\\hi\\")
            list_path.add(texture_path)
        return

    def _add_valid_object(self, items, types, to_copy, get_dependency=False, dependencies_assets=()):
        """
        Add valid objects of a specific types (can be a tuple of type) to the given list
        If get_depency is True, it will add the textures dependencies (if a JSON Asset Description is one of the items)
        Return the number of objects that has been added to the list
        """
        from smks_studio.flow.burrow.products.asset_description.blender import BlenderAssetDescription
        from pathlib import Path
        import json
        check_int = 0
        for item in items:
            if get_dependency:
                if isinstance(item, BlenderAssetDescription):
                    item_path = item.get_direct_read_path()
                    if 'VALID' in item_path:
                        with open(item_path, 'r') as json_file:
                            asset_description = json.load(json_file)
                            try:
                                list_textures = asset_description['textures']
                            except KeyError:
                                logging.getLogger("kabaret.smks_studio").warning(
                                    "%s : does not have attribute 'textures', I beg you to update it if you "
                                    "want its linked assets" % Path(item_path).parts[-1])
                                list_textures = ()

                            for texture_path in list_textures:
                                to_copy.add(texture_path)
                                self.get_different_texture_levels(texture_path,
                                                                  to_copy)  # Get the other level of textures
                            try:
                                list_libraries = asset_description['libraries']
                            except KeyError:
                                logging.getLogger("kabaret.smks_studio").warning(
                                    "%s : does not have attribute 'libraries', I beg you to update it if you want its linked assets" %
                                    Path(item_path).parts[-1])
                                list_libraries = ()

                            for object_linked in list_libraries:
                                to_copy.add(object_linked)
                                if "Actorize" in object_linked:
                                    dependent_asset = Path(object_linked.split("\\Actorize")[0]).parts[-1]
                                    dependencies_assets.append(dependent_asset)
                                if "Lookdev" in object_linked:
                                    dependent_asset = Path(object_linked.split("\\Lookdev")[0]).parts[-1]
                                    dependencies_assets.append(dependent_asset)

                        check_int += 1
            if types is not None:
                if isinstance(item, types):
                    try:  # Test if get_direct_read_path of the type has been override by the Firegreen Steeve - pass the "" param to doesn't get the /hi folder
                        item_path = item.get_direct_read_path("")
                    except TypeError:
                        item_path = item.get_direct_read_path()
                    if 'VALID' in item_path:
                        to_copy.add(item_path)
                        check_int += 1

        return check_int

    def _add_asset_kabaret_files(self, asset,
                                 dependencies_assets=None,
                                 get_maya_actor_anim=False,
                                 get_blender_actor_render_lo=False,
                                 get_blender_actor_render_hi=False,
                                 get_blender_actor_render_md=False,
                                 get_maya_actor_layout=False,
                                 get_maya_actor_gpu=False,
                                 get_blender_look_dev=False,
                                 get_textures_folder=False,
                                 get_dependencies=False
                                 ):
        """
        :param asset:
        :param dependencies_assets:
        :param get_maya_actor_anim:
        :param get_blender_actor_render_lo:
        :param get_blender_actor_render_hi:
        :param get_blender_actor_render_md:
        :param get_maya_actor_layout:
        :param get_maya_actor_gpu:
        :param get_blender_look_dev: Get
        :param get_textures_folder:  Get the texture folder valid from the output of the Surfacing task
        :param (bool) get_dependencies: If true, it will take all files inside the "BlenderAssetDescription" and get the related assets
        :return:
        """

        import logging
        from smks_studio.flow.burrow.project.asset.actors import MayaActor, MayaAnimActor, BlenderActorRenderHI, \
            BlenderActorRenderLO, BlenderActorRenderMD, MayaLayoutActor, MayaGPUActor, SceneDescriptionActor
        from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        logger = logging.getLogger("kabaret.smks_studio")

        is_background = isinstance(asset, SetTask)
        bool_retake = False
        to_copy = set()

        task_name = "Actorize"
        try:
            actorize_task = asset.get_task(task_name)
        except flow.MappedNameError:
            logger.warning("Asset %s has no task %s" % (asset.name(), task_name))
        else:
            out = actorize_task.outputs.mapped_items()
            output_type = []
            if not is_background:  # Check the asset is a Background
                if get_maya_actor_anim:
                    output_type.append(MayaAnimActor)
                if get_blender_actor_render_lo:
                    output_type.append(BlenderActorRenderLO)
                if get_blender_actor_render_hi:
                    output_type.append(BlenderActorRenderHI)
                if get_blender_actor_render_md:
                    output_type.append(BlenderActorRenderMD)
                if get_maya_actor_layout:
                    output_type.append(MayaLayoutActor)
                if get_maya_actor_gpu:
                    output_type.append(MayaGPUActor)
            else:
                output_type.append(SceneDescriptionActor)

            actor_number = self._add_valid_object(out, tuple(output_type), to_copy, get_dependencies,
                                                  dependencies_assets)

            actor_type_number = len(output_type)
            if get_dependencies and not is_background:
                actor_type_number += 1
            if actor_number < actor_type_number:
                if not is_background:
                    logger.warning("Asset %s : %d valid actor(s) or json asset description is missing" % (
                        asset.name(), actor_type_number - actor_number))
                else:
                    logger.warning("Asset %s background : scene Description is missing" % asset.name())
                bool_retake = True

        if get_blender_look_dev:
            task_name = "Lookdev"
            try:
                lookdev_task = asset.get_task(task_name)
            except flow.MappedNameError:
                logger.warning("Asset %s has no task %s" % (asset.name(), task_name))
            else:
                # Get files from Works
                works = lookdev_task.works.mapped_items()
                output_type = []

                output_type.append(BlenderLookdevWork)
                has_work = self._add_valid_object(works, tuple(output_type), to_copy)
                if has_work < len(output_type):
                    logger.warning("Asset %s : valid lookdev work is missing" % asset.name())
                    bool_retake = True
                # Get files from Output
                # out = lookdev_task.outputs.mapped_items()
                # Give get_dependencies to get the dependencies of the JSON BlenderAssetDescription
                # has_rendered = self._add_valid_object(out, RenderProduct, to_copy, self.get_dependencies.get())
                # has_rendered = self._add_valid_object(out, None, to_copy, get_dependencies, dependencies_assets)  # We give None because we just want dependencies

        # TODO: Get Surfacing task OUT
        if get_textures_folder:
            task_name = "Surfacing"
            try:
                surfacing_task = asset.get_task(task_name)
            except flow.MappedNameError:
                logger.warning("Asset %s has no task %s" % (asset.name(), task_name))
            else:
                out = surfacing_task.outputs.mapped_items()
                output_type = []

                output_type.append(TexturesFolderProduct)
                has_texture = self._add_valid_object(out, tuple(output_type), to_copy)
                if not has_texture:
                    logger.warning("Asset %s : valid texture folder is missing" % asset.name())

        if self.affect_kitsu.get():
            task_name = "Ubi_Deliver"
            try:
                ubi_deliver_task = asset.get_task(task_name)
            except flow.MappedNameError:
                logger.warning("Asset %s has no task %s" % (asset.name(), task_name))
            else:
                id = ubi_deliver_task._prod_tracker_id.get()
                if id:
                    prod_tracker = self.root().project().production_tracker_client()
                    try:
                        if bool_retake:
                            prod_tracker.set_task_status(id, "RTK TECH")
                            # TODO : Make name status bank instead of using the function to know the kitsu statuses name
                        else:
                            prod_tracker.set_task_status(id, "DELIVER")
                    except Exception:
                        logger.warning("Cannot update production tracker status for %s" % ubi_deliver_task.name())

        return to_copy

    def _add_asset_kitsu_files(self, asset, dst_folder, src_path, logger, bool_problem=False):
        """
        Download inside the given folder all the Reference preview and Lookdev preview of an asset and return paths
        """
        from smks_studio.flow.burrow.project.asset.lookdev import BlenderLookdevTask
        to_copy = []
        if self.output_files.reference_previews_from_kitsu.get():
            try:
                reference_task = asset.get_task("Reference")
            except flow.MappedNameError:
                pass
            else:
                task_id = reference_task._prod_tracker_id.get()
                if task_id:
                    prod_tracker = self.root().project().production_tracker_client()  # Get the prod tracker kitsu
                    reference_folder = os.path.join(reference_task.path_dirname(),
                                                    reference_task.path_basename())  # Get the reference folder from the Kabaret Task
                    reference_folder += "\\OUTPUTS\\VERSIONS"  # Put the the path as the other output
                    dst_ref_kitsu = os.path.join(dst_folder, os.path.relpath(reference_folder,
                                                                             src_path))  # Clean the path to get the final destination folder

                    task_files = prod_tracker.get_previews_and_attachments(task_id)
                    if task_files:
                        if not task_files[0]:
                            logger.warning("%s has no Reference preview file Kitsu" % asset.name())
                        else:
                            preview_format = "Imported_V%(version)03d\\%(original_name)s_V%(version)03d_%(subversion)03d.%(extension)s"  # Format of the preview file
                            to_copy = prod_tracker.download_previews(task_files[0], dst_ref_kitsu, preview_format)
                        # Comment because we don't need attachments anymore
                        # attachment_format = "%(name)s.%(extension)s"
                        # to_copy.append(prod_tracker.download_attachments(task_files[1], dst_ref_kitsu, attachment_format))
                    else:
                        logger.warning("%s has no Reference preview or attachment file Kitsu" % asset.name())

        if self.output_files.render_previews_from_kitsu.get():
            try:
                lookdev_task = asset.get_task_of_type(BlenderLookdevTask)
            except flow.MappedNameError:
                pass
            else:
                task_id = lookdev_task._prod_tracker_id.get()
                if task_id:
                    prod_tracker = self.root().project().production_tracker_client()  # Get the prod tracker kitsu
                    lookdev_folder = os.path.join(lookdev_task.path_dirname(),
                                                  lookdev_task.path_basename())  # Get the reference folder from the Kabaret Task
                    lookdev_folder += "\\OUTPUTS\\VERSIONS"  # Put the the path as the other output
                    dst_preview_kitsu = os.path.join(dst_folder, os.path.relpath(lookdev_folder,
                                                                                 src_path))  # Clean the path to get the final destination folder

                    task_files = prod_tracker.get_previews_and_attachments(task_id)
                    if task_files:
                        if not task_files[0]:
                            logger.warning("%s has no Lookdev preview file found in Kitsu" % asset.name())
                        else:
                            preview_format = "Rendered_V%(version)03d\\{}_Lookdev_V%(version)03d_%(subversion)03d.%(extension)s".format(
                                asset.name())  # Format of the lookdev file
                            to_copy = prod_tracker.download_previews(task_files[0], dst_preview_kitsu, preview_format)
                        # Comment because we don't need attachments anymore
                        # attachment_format = "%(name)s.%(extension)s"
                        # to_copy.append(prod_tracker.download_attachments(task_files[1], dst_lookdev_kitsu, attachment_format))
                    else:
                        logger.warning("%s has no Lookdev preview or attachment file found in Kitsu" % asset.name())
        return to_copy

    def remove_omit_asset_from_list(self, asset_list):
        """
        Remove the OMIT asset and return a list of asset that had been deleted
        :param asset_list: (str) list of asset name that the function will deleted the omit assets
        :return: a list of omit asset if the get_omit_asset param is not True
        """
        omit_assets = set()

        for asset_name in asset_list:
            asset = self._assets.get_mapped(asset_name)
            # Check if the asset is not OMIT
            if asset.is_cancelled():
                omit_assets.add(asset_name)
        for asset_name in omit_assets:
            asset_list.remove(asset_name)
        return omit_assets

    def remove_not_in_kitsu_asset_from_list(self, asset_list):
        """
        Remove the OMIT asset and return a list of asset that had been deleted
        :param asset_list: (str) list of asset name that the function will deleted the omit assets
        :return: a list of omit asset if the get_omit_asset param is not True
        """
        not_in_kitsu_assets = set()

        for asset_name in asset_list:
            asset = self._assets.get_mapped(asset_name)
            if not self.get_omit_or_none_asset.get():  # If the asset isn't in Kitsu the ID is 0
                # Check if the asset is not None
                if asset.status.get() is None or asset._prod_tracker_id.get() == 0:
                    not_in_kitsu_assets.add(asset_name)
        for asset_name in not_in_kitsu_assets:
            asset_list.remove(asset_name)
        return not_in_kitsu_assets

    def remove_kitsu_already_delivered_from_list(self, asset_list):
        """
        :param asset_list: List of assets to check
        :return: Return list of asset that have been already delivered in Kitsu
        """
        asset_delivered = set()

        for asset_name in asset_list:
            asset = self._assets.get_mapped(asset_name)
            try:
                ubideliver_task = asset.get_task("Ubi_Deliver")
            except flow.MappedNameError:
                pass
            else:
                ubideliver_task.status.update_from_prod_tracker()
                if ubideliver_task.status.get() == "DELIVER":
                    asset_delivered.add(asset_name)

        for asset_name in asset_delivered:
            asset_list.remove(asset_name)

        return asset_delivered

    def _update_assets_kitsu_status(self, asset_list):
        """
        :param asset_list: List of asset that will be update from Kitsu
        :return:
        """
        for asset_name in asset_list:
            asset = self._assets.get_mapped(asset_name)
            asset.status.update_from_prod_tracker()
            try:
                asset._sync_with_prod_tracker.run("")
            except:
                logger.warning("%s not found in kitsu" % asset_name)

    def log_info_deliver_and_omitted(self, logger,
                                     asset_delivered,
                                     omit_assets,
                                     not_in_kitsu_assets,
                                     kitsu_delivered):
        """
        :param (Logger) logger: logger to use
        :param set asset_delivered: list of asset name which are deliver
        :param set omit_assets: list of asset name which are omit
        :param set not_in_kitsu_assets: list of asset name which are not in Kitsu
        :param set kitsu_delivered: list of asset that have already been delivered
        :return:
        """
        # Log information asset(s) deliver and omitted
        asset_number = len(asset_delivered)
        asset_omit_number = len(omit_assets)
        asset_not_in_kitsu_number = len(not_in_kitsu_assets)
        asset_delivered_number = len(kitsu_delivered)

        log_informations = "%d asset" % asset_number
        log_informations += 's' if asset_number > 1 else ''
        log_informations += " has been deliver "
        if not self.get_omit_or_none_asset.get():
            if asset_omit_number > 0:
                log_informations += "| "
                log_informations += ', '.join(omit_assets)
                if asset_omit_number == 1:
                    log_informations += " was omit"
                else:
                    log_informations += " were omit"
            if asset_not_in_kitsu_number > 0:
                log_informations += "| "
                log_informations += ', '.join(not_in_kitsu_assets)
                if asset_not_in_kitsu_number == 1:
                    log_informations += " wasn't in Kitsu"
                else:
                    log_informations += " were not in Kitsu"

        if not self.get_kitsu_already_delivered_asset.get():
            if asset_delivered_number > 0:
                log_informations += "| "
                log_informations += ', '.join(kitsu_delivered)
                if asset_delivered_number == 1:
                    log_informations += " is already delivered in Kitsu"
                else:
                    log_informations += " are already delivered in Kitsu"

        logger.info(log_informations)

    def process(self, process_assets=True):
        import shutil
        import json

        from smks_studio.utils.file import file_modification_date, UPDATE_IF_EXISTS

        logger = logging.getLogger("kabaret.smks_studio")
        # logger.addHandler()
        dst_folder = self.destination_folder.get()
        package_name = self.package_name.get()
        src_path = os.path.dirname(self.root().project().path())

        to_copy_from_kabaret = set()

        if not os.path.isdir(dst_folder):
            os.makedirs(dst_folder)

        # Init CSV and HTML
        self.init_report(dst_folder, package_name)
        with self.open_report_table(self.REPORT_HEADER):
            #  Travel all assets/assets selected by the user

            #  Pass through all assets that are selected
            asset_to_deliver = list(self.to_package.get())

            asset_already_get = set()
            i = 0

            omit_assets = set()
            not_in_kitsu_assets = set()
            kitsu_already_deliver = set()
            self._update_assets_kitsu_status(asset_to_deliver)  # Update kitsu Status
            if not self.get_omit_or_none_asset.get():
                #  Remove asset_to_deliver of the omit assets
                omit_assets.update(self.remove_omit_asset_from_list(asset_to_deliver))
                #  Remove asset that are not connected with Kitsu
                not_in_kitsu_assets.update(self.remove_not_in_kitsu_asset_from_list(asset_to_deliver))

            if not self.get_kitsu_already_delivered_asset.get():
                #  Remove asset that have already been delivered
                kitsu_already_deliver.update(self.remove_kitsu_already_delivered_from_list(asset_to_deliver))

            while asset_to_deliver:  # Iterate until asset_to_deliver is empty

                length_asset_list = len(asset_to_deliver)
                length_total_asset = length_asset_list + len(asset_already_get)
                asset_name = asset_to_deliver.pop()
                log_message = "Asset copy %(asset_name)s %(i)d/%(asset_numbers)d \nprogress:%(progress_bar)s"
                dict_log = dict(
                    asset_name=asset_name,
                    i=i + 1,
                    asset_numbers=length_total_asset,
                    progress_bar=(i + 1 / length_total_asset)
                )
                #  Process the corresponding asset
                logger.info(log_message % dict_log)

                asset = self._assets.get_mapped(asset_name)
                dependencies_assets = []

                to_copy_from_kabaret.update(self._add_asset_kabaret_files(
                    asset,
                    dependencies_assets=dependencies_assets,
                    get_maya_actor_anim=self.output_files.maya_actor_anim.get(),
                    get_blender_actor_render_lo=self.output_files.blender_actor_render_lo.get(),
                    get_blender_actor_render_hi=self.output_files.blender_actor_render_hi.get(),
                    get_blender_actor_render_md=self.output_files.blender_actor_render_md.get(),
                    get_maya_actor_layout=self.output_files.maya_actor_layout.get(),
                    get_maya_actor_gpu=self.output_files.maya_actor_gpu.get(),
                    get_blender_look_dev=self.output_files.blender_look_dev.get(),
                    get_textures_folder=False,
                    get_dependencies=self.get_dependencies.get()
                ))
                self._add_asset_kitsu_files(asset, dst_folder, src_path, logger)

                asset_already_get.add(asset_name)

                self._update_assets_kitsu_status(dependencies_assets, logger)  # Update Kabaret assets status from Kitsu
                if not self.get_omit_or_none_asset.get():
                    #  Remove asset_to_deliver of the omit assets
                    omit_assets.update(self.remove_omit_asset_from_list(dependencies_assets))
                    #  Remove asset that are not connected with Kitsu
                    not_in_kitsu_assets.update(self.remove_not_in_kitsu_asset_from_list(dependencies_assets))

                if self.make_json_dependencies.get():
                    json_dependencies = {asset_name: dependencies_assets}
                    json_dst_folder = os.path.join(dst_folder, asset.path().replace(src_path, ''))
                    if not os.path.isdir(json_dst_folder):
                        os.makedirs(json_dst_folder)
                    json_path = os.path.join(json_dst_folder, asset_name + '_dependencies.json')
                    with open(json_path, 'w') as jsonFile:
                        json.dump(json_dependencies, jsonFile, indent=2)

                if not self.get_kitsu_already_delivered_asset.get():
                    #  Remove asset that have already been delivered
                    kitsu_already_deliver.update(self.remove_kitsu_already_delivered_from_list(dependencies_assets))

                for dependency_asset in dependencies_assets:
                    if dependency_asset not in asset_already_get:
                        asset_to_deliver.append(dependency_asset)
                i += 1

        self.csv_writer.writerow([])
        result = {}

        try:
            if to_copy_from_kabaret:
                with self.open_report_table(["Delivered Files"]):
                    copy_progress_coef = 75.0 / len(to_copy_from_kabaret)
                    # copy all files
                    for j, src in enumerate(sorted(to_copy_from_kabaret)):
                        if not src:
                            continue
                        if '|' in src:
                            src, dst_basename = src.split('|')
                            if not os.path.exists(src):
                                continue
                            dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                            dst = os.path.join(os.path.dirname(dst), dst_basename)
                        else:
                            if not os.path.exists(src):
                                continue

                            if src_path.replace('\\', '/') in src.replace('\\', '/'):
                                dst = os.path.join(dst_folder, os.path.relpath(src.replace('\\', '/'), src_path))
                            else:
                                logger.warning(
                                    "%s is not in %s" % (src.replace('\\', '/'), src_path.replace('\\', '/')))
                                continue

                        result[src] = dst

                        if self.check_and_remove_covid.get():
                            # Sanity check & remove and  of Maya Scene
                            if src.endswith(".ma"):
                                remove = False
                                lines = []
                                with open(src, encoding='latin-1', mode="r") as fp:
                                    logger.info("Sanity check of file %s \nprogress:%s"
                                                % (src, 25 + j * copy_progress_coef))
                                    for line in fp.readlines():
                                        if any(issue in line for issue in ("vaccine_gene", "breed_gene", "leukocyte")):
                                            remove = True
                                            logger.warning("%s Maya Files was infected." % src)
                                        elif not line.startswith('\t'):
                                            remove = False
                                        if remove:
                                            print(line)
                                        else:
                                            lines.append(line)
                                with open(src, 'w', encoding='latin-1') as fp:
                                    fp.writelines(lines)

                        logger.info("File Copy %s \n-> %s \nprogress:%s"
                                    % (src, dst, 25 + j * copy_progress_coef))

                        try:
                            os.makedirs(os.path.dirname(dst))
                        except OSError:
                            pass
                        try:
                            if os.path.isfile(src):
                                if file_modification_date(dst) + 50 < file_modification_date(src):
                                    shutil.copyfile(src, dst)
                                    if os.stat(src).st_size < 200:
                                        logger.warning("%s Files is curiously small " % src)
                            else:
                                shutil.copytree(src, dst)
                        except Exception as e:
                            print(e)
                        else:
                            self.add_report_row([dst])

                    if self.get_alex_common_ressources.get():
                        # Add COMMON RESSOURCES
                        dst = dst_folder + "\\RRSpecial\\COMMON_RESOURCES"
                        try:
                            os.makedirs(dst)
                        except OSError:
                            pass
                        logger.info("Copy Common Resources will take a some times... Please be patient \nprogress:%s"
                                    % ("80"))
                        copy_folder("Q:\\UBI_Asset_deliver\\2021_07_06_communRessources\\RRSpecial\\COMMON_RESOURCES",
                                    dst, if_exists_behavior=UPDATE_IF_EXISTS,
                                    logger=logging.getLogger("kabaret.smks_studio.common_resources").info)
            else:
                logger.warning("Nothing to copy !")
        except Exception as e:
            logger.warning(e)

        logger.info("assets Packaging\nPost Process")

        self.log_info_deliver_and_omitted(logger, asset_already_get, omit_assets, not_in_kitsu_assets,
                                          kitsu_already_deliver)

        self.close_report()

        logging.getLogger("kabaret.smks_studio").info("assets Packaging\nprogress:100")
        #  logger.removeHandler()


class AddAsset(AddTask):
    _asset = flow.Parent()
    task_name = flow.Param("", TaskName)
    pack = flow.Param("", PackValue).ui(tooltip="Define specific pack for this asset, \n"
                                                "for now, existing packs corresponds to movies,\n"
                                                "set it to the name of the project if you don't want "
                                                "to assign it to a specific pack")

    connect_to_prod_tracker = flow.Param(True, SendToProdTrackerValue).ui(tooltip="Ensure asset exists "
                                                                                  "in production tracker, "
                                                                                  "and links it to the "
                                                                                  "corresponding asset in kabaret")

    role = indexed_relation(flow.Param("", AssetRoleValue), 4).ui(tooltip=role_tooltip)

    def run(self, button):
        if button is self.CANCEL:
            return

        super(AddAsset, self).run(button)

        # Configure asset
        asset = self.get_tasks().get_mapped(self.task_name.get())
        asset.role.set(self.role.get())
        asset.change_pack(self.pack.get())


class Assets(Tasks):
    ICON = 'bank'
    TYPENAME = "Bank Production"

    settings = flow.Child(AssetsSettings)
    default_cam = SmksConnection(CameraAsset)

    display_limits = flow.Param(30)

    edit_settings = flow.Child(GoToSettings)
    ingest = flow.Child(IngestAssets)
    add_task = flow.Child(AddAsset).ui(label="Add Asset")
    _sync_from_prod_tracker = flow.Child(SyncFromProdTracker).ui(label="Synchronize From Prod Tracker")

    _prod_tracker_id = flow.Param()

    with flow.group("Delivery"):
        make_delivery = flow.Child(MakeAnimaDelivery)
        make_ubi_delivery = flow.Child(MakeUbiDelivery)

    def columns(self):
        columns = super(Assets, self).columns()
        columns.insert(2, "Role")
        columns.extend(["Pack", "Connected"])
        return columns

    def _fill_row_cells(self, row, task):
        from smks_studio.utils import color
        super(Assets, self)._fill_row_cells(row, task)
        if task.is_connected():
            message = "<font color={}>Yes<font/>".format(color.VALID_COLOR)
        else:
            message = "<font color={}>No<font/>".format(color.SECONDARY_COLOR)

        row["Pack"] = task.pack.get()
        row["Connected"] = message
        row["Role"] = task.role.get()

    def mapped_type(cls):
        return Asset

    def _filter_item(self, item_name, filters, extra_filters):
        for filter in filters:
            if 'check:' in filter:
                requested_check = filter.split('check:')[-1].lower()
                item = self.get_mapped(item_name)
                actor = item.get_task_of_type(ActorizationTask)
                if actor:
                    check = actor.last_status.get().lower()
                    if requested_check in check:
                        return item
                    else:
                        return None
            if 'type:' in filter:
                requested_type = filter.split('type:')[-1].lower()
                item = self.get_mapped(item_name)
                type = item.TYPENAME.lower()
                if requested_type in type:
                    return item
                else:
                    return None
        return super(Assets, self)._filter_item(item_name, filters, extra_filters)

    def available_task_types(self):
        return {
            PropTask.TYPENAME: PropTask,
            MattePaintingTask.TYPENAME: MattePaintingTask,
            CharTask.TYPENAME: CharTask,
            SetTask.TYPENAME: SetTask,
            CameraAsset.TYPENAME: CameraAsset,
        }

    def get_default_cam(self, create=True):
        """
        Gets the default asset camera (first CameraAsset founded in the bank if not defined)
        and creates a Camera Asset named "Camera" if the 'create' option is True.
        :param create: Option that creates the camera if it doesn't exists
        :return: Camera asset
        :rtype: CameraAsset
        """
        from smks_studio.flow.burrow.project.asset.actors import MayaAnimActor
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
            actor = cam.get_task_of_type(ActorizationTask)
            if actor:
                product = actor.get_product_of_type(MayaAnimActor)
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
            ui["page_size"] = self.display_limits.get()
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
