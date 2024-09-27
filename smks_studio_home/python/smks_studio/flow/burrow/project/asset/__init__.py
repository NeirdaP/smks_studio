"""
Asset Module
"""
import getpass
import logging
import os
import csv
import gazu

from kabaret import flow

from smks_kabaret import flow as smks_flow
from smks_kabaret.flow import SmksObject, SmksAction, SmksConnection, indexed_relation
from smks_kabaret.flow.user import UserType
from smks_kabaret.utils import copy_child
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue, ConnectToProdTrackerAction
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.settings.montage import Montage
from smks_studio.utils.file import copy_folder
from smks_studio.flow.common.prod_trackers import ProdTrackerAction
from smks_studio.flow.common.settings.project_settings import Settings
from smks_studio.flow.common.task import OpenProdTracker
from smks_studio.flow.common.task import TaskStatusValue, AssignedUser, STATUS_DONE, ChangeTaskTypeAction
from smks_studio.flow.common.task import UpdateFromProdTracker
from smks_studio.flow.common.task.tasks import AddTask, TaskName
from smks_studio.flow.common.task.tasks import Tasks, CopyAssetsAction
from smks_studio.flow.common.entity import Entity, EntityWithMontage
from smks_studio.utils import color
from smks_studio.utils.flow_utils import ActionMirror
from .actors import ActorizationTask
from .asset_task import AssetProductTask
from .camera import MakeCameraJobs, SubmitMakeCameraJob
from .ingest import IngestTask
from .shading import BlenderShadingTask, MayaShadingTask, MayaRenderActor
from .mod import ModTask
from .role import AssetRoleValue
from .rig import RigTask, MayaLayoutActor, MayaAnimActor, MayaGPUActor
from .facial import FacialTask
from .groom import GroomAssetTask
from .texturing import TexturingTask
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
    TASK_COLORS = {
        ModTask.TYPENAME: (133, 66, 66, 255),
        RigTask.TYPENAME: (155, 134, 69, 255),
        FacialTask.TYPENAME: (69, 155, 69, 255),
        TexturingTask.TYPENAME: (69, 130, 155, 255),
        GroomAssetTask.TYPENAME: (91, 69, 155, 255),
        MayaShadingTask.TYPENAME: (155, 69, 154, 255),
        ActorizationTask.TYPENAME: (78, 78, 78, 255)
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
        if item_name.lower() == 'asset_status':
            return None
        if item_name.lower() == 'actorize':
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


class AssetMontage(Montage):

    def get_render_range(self):
        # TODO: make it dynamics
        return 1, 250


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
                force=True, do_publish=True, do_validate=True
            )

class GetLinkedCharsAction(SmksAction):
    ICON = "factory"
    _asset = flow.Parent()
    results = flow.Param("").ui(editable=False)

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.results.set("")

    def needs_dialog(self):
        return True

    def run(self, button):        
        print(self._asset)
        print(type(self._asset))
        containing_characters = []

        # get all assets on the project 
        #print("assets on the project:")
        for item in self._asset._assets.mapped_items():
            #if item.TYPENAME == "Char" and item.name() == "allergologue001":
            if item.TYPENAME == "Char":

                #print("\nChecking casting on character:")
                #print(item)
                cast_items = item.casting.mapped_items()
                if cast_items:
                #    print(cast_items)

                    #print("Subcasting of the asset:")
                    for casted_item in cast_items:
                        #print(casted_item)
                        #print(casted_item.casting.mapped_items())
                        subcasted_items = casted_item.casting.mapped_items()

                        for subcast_item in subcasted_items:
                            #print("subcast item asset:")
                            #print(subcast_item.asset.get().name())
                            if subcast_item.asset.get().name() == self._asset.name():
                                containing_characters.append(item)
                                break


        #print("For the selected asset, these are the containing characters:")
        #print(containing_characters)
        self.results.set("\n".join(c.name() for c in containing_characters))
        return self.get_result(close=False)

class Asset(EntityWithMontage):
    """
    Asset Object

    You create a task of these types:
     * :py:class:`smks_studio.flow.burrow.project.asset.ingest.IngestTask`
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
        BlenderShadingTask: 45,
        MayaShadingTask: 45,
        ActorizationTask: 50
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
    role = flow.Param("", AssetRoleValue)  # type: AssetRoleValue
    tags = flow.Param("").ui(tooltip="Comma separated list of tags")

    sources = flow.Child(AssetSourcesFolder)
    montage = flow.Child(AssetMontage).ui(hidden=True)
    casting = flow.Child(Casting).ui(show_filter=True)
    tasks = flow.Child(AssetTasks).ui(inline_view=True, default_height=100, expanded=True)  # type: AssetTasks

    change_pack_action = flow.Child(ChangePack).ui(label="Change Pack")
    connect_to_prod_tracker_action = flow.Child(ConnectToProdTrackerAction)
    open_mod = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Mod")
    open_texturing = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Texturing")
    open_shading = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Shading")
    open_rig = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True, label="Open Rig")
    generate_asset = flow.Child(GenerateAssetAction)
    get_linked_chars = flow.Child(GetLinkedCharsAction)


    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenAssetProdTracker)
        _sync_from_prod_tracker = flow.Child(UpdateFromProdTracker)

    with flow.group("Tech"):
        change_type = flow.Child(ChangeAssetTypeAction).ui(hidden=True)

    def __init__(self, parent, name):
        super(Asset, self).__init__(parent, name)
        self.pack.set_default_value("")
        settings = self.root().project().settings
        shading_task_type = settings.get_shading_task_type()

        self.task_types = {
            RigTask.TYPENAME: RigTask,
            ModTask.TYPENAME: ModTask,
            FacialTask.TYPENAME: FacialTask,
            TexturingTask.TYPENAME: TexturingTask,
            GroomAssetTask.TYPENAME: GroomAssetTask,
            shading_task_type.TYPENAME: shading_task_type,
        }

        try:
            self.tasks.get_mapped("Product_Creation")
        except flow.MappedNameError:
            pass
        else:
            self.tasks.remove("Product_Creation")

    def get_casting(self):
        return self.casting
    
    def get_tags(self):
        return [tag.strip() for tag in self.tags.get().lower().split(",")]
    
    def change_pack(self, pack_name):
        project = self.root().project()
        self.pack.set(pack_name)
        if self.is_connected():
            prod_tracker = project.production_tracker_client()
            if pack_name == project.name():
                pack_name = ""
            prod_tracker.change_pack(self.name(), pack_name)

    def connect_to_prod_tracker(self):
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
        # Also connect all tasks of asset
        for task in self.tasks.mapped_items():
            task.connect_to_prod_tracker()

        self.touch()

    def get_task_of_type(self, task_type, create=False, strict=False):
        """
        :param type task_type:
        :param bool create: create a task of this type if not exists
        :param bool strict: if True, find exactly this type and not a subclass
        :rtype: AssetProductTask
        """
        return super().get_task_of_type(task_type, create, strict)

    def get_child_relative_oid(self, relation):
        task = None  # type: None|AssetProductTask
        if relation is Asset.open_mod:
            task = self.get_task_of_type(task_type=ModTask)
        elif relation is Asset.open_texturing:
            task = self.get_task_of_type(task_type=TexturingTask)
        elif relation is Asset.open_rig:
            task = self.get_task_of_type(task_type=RigTask)
        elif relation is Asset.open_shading:
            task = self.get_task_of_type(task_type=BlenderShadingTask)

        if not task:
            # Beware to return Super if there are get_child_relative_oid in a parent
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
        return "{}{}".format(self.name(), MayaBifrostActor.SET_SUFFIX)

    def get_render_actor_set_name(self):
        from smks_studio.flow.burrow.project.asset.shading import MayaRenderActor
        return "{}{}".format(self.name(), MayaRenderActor.SET_SUFFIX)

    def get_bake_output_set_name(self):
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        return "{}{}".format(self.name(), MayaAlembicBaked.SET_SUFFIX)

    def get_mod_facial_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembicFacial
        return "{}{}".format(self.name(), MayaModAlembicFacial.SET_SUFFIX)

    def get_gpu_controller_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor
        return "{}{}".format(self.name(), MayaGPUActor.CONTROLLER_SET_SUFFIX)

    def get_bksn_set_name(self):
        return "{}_BKSN".format(self.name())

    def get_mod_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        return "{}{}".format(self.name(), MayaModAlembic.SET_SUFFIX)

    def get_substance_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.mod import MayaSmoothedModFBX
        return "{}{}".format(self.name(), MayaSmoothedModFBX.SET_SUFFIX)

    def get_posing_output_set_name(self):
        from .shared import MayaPosingOutputAlembic
        return "{}{}".format(self.name(), MayaPosingOutputAlembic.SET_SUFFIX)

    def get_additional_output_set_name(self):
        from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic
        return "{}{}".format(self.name(), MayaAdditionalOutputAlembic.SET_SUFFIX)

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
        return dict(
            (task.TYPENAME, task) for task in self.task_types.values()
        )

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
            if name == "Actorize":
                continue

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

    def unit_test(self):
        mod_task = self.get_task_of_type(task_type=ModTask, create=True)
        mod_task.unit_test()
        rig_task = self.get_task_of_type(task_type=RigTask, create=True)
        rig_task.unit_test()
        shading_task = self.get_task_of_type(task_type=MayaShadingTask, create=True)
        shading_task.unit_test()

    def has_variation(self):
        return any([item.is_variation() for item in self.casting.mapped_items()])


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

    ASSET_TYPE = 'FX'
    ASSET_SHORT_TYPE = 'FX'
    FOLDER = 'FX'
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
        "Library": LibraryTask,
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
        self._running.set(getpass.getuser())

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


class AddAsset(AddTask):
    _asset = flow.Parent()
    task_name = flow.Param("", TaskName)
    tags = flow.Param("").ui(tooltip="Comma separated list of tags to apply to this asset")
    pack = flow.Param("", PackValue).ui(tooltip="Define specific pack for this asset, \n"
                                                "for now, existing packs corresponds to movies,\n"
                                                "set it to the name of the project if you don't want "
                                                "to assign it to a specific pack")

    connect_to_prod_tracker = flow.Param(True, SendToProdTrackerValue).ui(tooltip="Ensure asset exists "
                                                                                  "in production tracker, "
                                                                                  "and links it to the "
                                                                                  "corresponding asset in kabaret")

    role = indexed_relation(flow.Param("", AssetRoleValue), 4).ui(
        tooltip=AssetsSettings.__doc__
    )

    def _add_task(self, connect_to_prod_tracker=False):
        asset = super(AddAsset, self)._add_task(connect_to_prod_tracker)
        if asset is not None:
            asset.role.set(self.role.get())
            asset.tags.set(self.tags.get())
        return asset

    def _connect_task_to_prod_tracker(self, asset):
        super(AddAsset, self)._connect_task_to_prod_tracker(asset)
        asset.change_pack(self.pack.get())

class Line():
    """
    Presenter class to easily fill a csv file.
    """
    def __init__(self, asset_name="N/A", episodes="N/A", asset_type="N/A", type_status="N/A", pack_design_status="N/A", modeling_status="N/A", texturing_status="N/A", shading_status="N/A", shading_deliver_status="N/A", rig_status="N/A", rig_deliver_status="N/A", usable_status="N/A", asset_of="N/A"):
        self.asset_name = asset_name
        self.episodes = episodes
        self.asset_type = asset_type
        self.type_status = type_status
        self.pack_design_status = pack_design_status
        self.modeling_status = modeling_status
        self.texturing_status = texturing_status
        self.shading_status = shading_status
        self.shading_deliver_status = shading_deliver_status
        self.rig_status = rig_status
        self.rig_deliver_status = rig_deliver_status
        self.usable_status = usable_status
        self.asset_of = asset_of

    @property
    def episodes(self):
        return self._episodes
    
    @episodes.setter
    def episodes(self, value):
        if not value:
            self._episodes = "N/A"
        elif isinstance(value, str):
            self._episodes = value
        elif isinstance(value, set):
            self._episodes = ",".join(list(value))
        else:
            raise KeyError(f"Value {value} should be of type str() or set() or None but is of type {type(value)}")

    def format_as_str(self):
        return ",".join(self.format_as_ordered_list())

    def format_as_ordered_list(self):
        return [self.asset_name, self.episodes, self.asset_of, self.asset_type, self.type_status, self.pack_design_status, self.modeling_status, self.texturing_status, self.shading_status, self.shading_deliver_status, self.rig_status, self.rig_deliver_status, self.usable_status]


class ExportKitsuAssetList(SmksAction):
    '''
    Script permettant d'exporter la liste de tous les assets du projet depuis Kitsu sous forme la forme d'un fichier CSV.
    Les infos récupérées et le formattage du CSV ont été défini par les prods de JOBS.
    '''
    ICON = 'kitsu-fleche'
    download_path = flow.Param("G:\\Drive partagés\\production\\_productionsEnCours\\jobs\\documents\\kitsu_asset_tracking.csv")

    def needs_dialog(self):
        return True
    
    def run(self, button):
        kitsu_url = "https://supamonks.cg-wire.com"
        gazu.set_host(f"{kitsu_url}/api")
        gazu.set_event_host(kitsu_url)
        gazu.log_in("supaservice@supamonks.com", "8dGYZqby!$JqWy")

        jobs_project = gazu.project.get_project_by_name("JOBS")
        assets = gazu.asset.all_assets_for_project(jobs_project)

        with open(self.download_path.get(), "w", newline='') as csv_file: #newline arg setted to prevent windows from creating blank line in csv file
            writer = csv.writer(csv_file)
            headers = Line(asset_name="Asset",
                        episodes="Episodes",
                        asset_of="Asset Of",
                        asset_type="AssetType",
                        type_status="Type",
                        pack_design_status="Pack Design",
                        modeling_status="Modeling",
                        texturing_status="Texturing",
                        shading_status="Shading",
                        shading_deliver_status="ShadingDeliver",
                        rig_status="Rig",
                        rig_deliver_status="Rig Deliver",
                        usable_status="Usable").format_as_ordered_list()

            writer.writerow(headers)
            total_assets = len(assets)
            for i, asset in enumerate(assets):
                if i % 10 == 0:
                    print(f"{i}/{total_assets} traités")

                # Episodes where asset appears
                casted_in_episode = set()
                for casted in gazu.casting.get_asset_cast_in(asset):
                    if 'episode_name' in casted.keys():
                        casted_in_episode.add(casted.get('episode_name'))

                # Asset Type
                asset_type = gazu.asset.get_asset_type_from_asset(asset)
                
                line = Line(
                    asset_name=asset.get('name'),
                    episodes=casted_in_episode,
                    asset_type=asset_type.get('name')
                    )
                
                # Asset Metadata
                if asset.get('data','None'):
                    asset_of = asset.get('data').get('asset_of', None)
                    if asset_of:
                        line.asset_of = asset_of

                # Asset Tasks
                asset_tasks = gazu.task.all_tasks_for_asset(asset)

                for task in asset_tasks:
                    if task.get('task_type_name') == "Type":
                        line.type_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Pack Design":
                        line.pack_design_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Modeling":
                        line.modeling_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Texturing":
                        line.texturing_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Shading":
                        line.shading_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "ShadingDeliver":
                        line.shading_deliver_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Rig":
                        line.rig_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Rig Deliver":
                        line.rig_deliver_status = task.get('task_status_name')
                    elif task.get('task_type_name') == "Usable":
                        line.usable_status = task.get('task_status_name')
            
                writer.writerow(line.format_as_ordered_list())


class Assets(Tasks):
    ICON = 'bank'
    TYPENAME = "Bank Production"

    settings = flow.Child(AssetsSettings)  # type: AssetsSettings
    default_cam = SmksConnection(CameraAsset)

    # ingest = flow.Child(IngestAssets)
    add_task = flow.Child(AddAsset).ui(label="Add Asset")
    edit_settings = flow.Child(GoToSettings)
    sync_from_prod_tracker = flow.Child(SyncFromProdTracker).ui(label="Synchronize From Prod Tracker")
    export_asset_list = flow.Child(ExportKitsuAssetList).ui(label="Export Asset List from Kitsu (csv)")
    _prod_tracker_id = flow.Param()

    def columns(self):
        columns = super(Assets, self).columns()
        columns.insert(2, "Role")
        columns.extend(["Pack", "Connected", "Tags", "Has Variation"])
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
        row["Has Variation"] = task.has_variation()
        row["Tags"] = task.tags.get()

    def _fill_row_style(self, style, task, row):

        style["Title_icon"] = ("icons.flow", task.ICON)
        if task.casting.mapped_names():
            style["foreground-color"] = color.INFO_COLOR
        if task.has_variation():
            style["foreground-color"] = color.FOREST_GREEN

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

    def mapped_type(cls):
        return Asset

    def available_task_types(self):
        return {
            PropTask.TYPENAME: PropTask,
            MattePaintingTask.TYPENAME: MattePaintingTask,
            CharTask.TYPENAME: CharTask,
            CameraAsset.TYPENAME: CameraAsset,
            FXAssetTask.TYPENAME: FXAssetTask
        }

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
        self.add_task.task_type.set(PropTask.TYPENAME)
        self.add_task.task_name.set("zzAssetDev")
        self.add_task.role.set("primary")
        self.add_task.connect_to_prod_tracker.set(False)
        self.add_task.run(self.add_task.OK)
        # add tasks to the new asset
        asset = self.get_mapped("zzAssetDev")
        asset.unit_test()
