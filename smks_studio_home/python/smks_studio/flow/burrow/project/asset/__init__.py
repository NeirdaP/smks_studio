# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksObject, SmksAction
from smks_studio.flow.organ.project.settings import Settings

from smks_studio.flow.supa_nexus.dpa.task.tasks import TasksGroupTask
from smks_studio.flow.supa_nexus.dpa.task import ProductTask
from smks_studio.flow.common.task.tasks import Tasks


class AssetsTasks(Tasks):

    def columns(self):
        return ["Title"]

    def path(self):
        return self.path_dirname()

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name()
        ))


class AssetTask(TasksGroupTask):

    ASSET_TYPE = 'Asset'
    ASSET_SHORT_TYPE = ''
    FOLDER = 'assets'
    TYPE = ASSET_TYPE

    tasks = flow.Child(AssetsTasks).ui(inline_view=True, default_height=150, expanded=True)

    def __init__(self, parent, name):
        from smks_studio.flow.burrow.work_files.maya.setup import MayaSetup
        from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdev

        super(AssetTask, self).__init__(parent, name)
        # if not self.tasks.mapped_names():
        #     task = self.tasks.add("Modeling", ProductTask)
        #     task = self.tasks.add("Rigging", ProductTask)
        #     task.add_work_file("%s_Rigging" % self.name(), MayaSetup)
        #     task = self.tasks.add("LookDev", ProductTask)
        #     task.add_work_file("%s_LookDev" % self.name(), BlenderLookDev)

    def path_dirname(self):
        return os.path.join(super(AssetTask, self).path_dirname(), self.FOLDER)

    def available_task_types(self):
        return {
            ProductTask.TYPE: ProductTask,
        }

    def files_prefix(self):
        return '%s_%s' % (self.ASSET_SHORT_TYPE, self.name())


class PropTask(AssetTask):
    ASSET_TYPE = 'Prop'
    ASSET_SHORT_TYPE = 'PR'
    FOLDER = 'PROPS'

    TYPE = ASSET_TYPE


class CharTask(AssetTask):
    ASSET_TYPE = 'Char'
    ASSET_SHORT_TYPE = 'CH'
    FOLDER = 'CHARS'

    TYPE = ASSET_TYPE


class SetTask(AssetTask):
    ASSET_TYPE = 'Background'
    ASSET_SHORT_TYPE = 'BG'
    FOLDER = 'BGS'

    TYPE = ASSET_TYPE


class CamTask(AssetTask):
    ASSET_TYPE = 'Cam'
    ASSET_SHORT_TYPE = 'CAM'
    FOLDER = 'CAMS'

    TYPE = ASSET_TYPE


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
        result_dict = super(AssetsSettings, self).as_dict()
        result_dict.update(self.global_settings.as_dict())
        return result_dict


class GoToSettings(flow.Action):

    _assets = flow.Parent()

    def run(self, button):
        return self.get_result(goto=self._assets.settings)


class SyncWithProdTracker(SmksAction):

    _assets = flow.Parent()

    _running = flow.BoolParam()

    DEFAULT_MESSAGE = "Synchronise with production tracker:"
    OK = "Synchronise"

    PROD_TRACKER_TYPES = {
        "Props": PropTask,
        "FX": PropTask,
        "Chars": CharTask,
        "Characters": CharTask,
        "Sets": SetTask,
        "Environment": SetTask,
        "Cams": CamTask,
    }

    def __init__(self, parent, name):
        super(SyncWithProdTracker, self).__init__(parent, name)
        self._sync_process = None

    def get_buttons(self):
        if self._running.get():
            self.message.set("Synchronizing is currently running")
            return [self.CANCEL]
        return super(SyncWithProdTracker, self).get_buttons()

    def synchronize(self, prod_tracker_assets):
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger('kabaret.smks_studio.asset')

        max = float(len(prod_tracker_assets))
        for i, asset in enumerate(prod_tracker_assets):
            name = asset['name']
            logger.info("Synchronize %r\nprogress:%s" % (name, 100*(i+1)/max))
            if not self._assets.has_mapped_name(name):
                asset_object = self._assets.add(name, self.PROD_TRACKER_TYPES[asset["type"]])
            else:
                self._assets.change_type(name, self.PROD_TRACKER_TYPES[asset["type"]])
                asset_object = self._assets.get_mapped(name)
            asset_object._prod_tracker_id.set(asset['id'])
            tasks = prod_tracker.get_tasks(asset)
            print(name, "Tasks:", [task['type']['name'] for task in tasks])
            for task in tasks:
                task_name = task['type']['name']
                if not asset_object.tasks.has_mapped_name(task_name):
                    task_object = asset_object.tasks.add(task_name, ProductTask)
                else:
                    task_object = asset_object.tasks.get_mapped(task_name)
                task_object._prod_tracker_id.set(task['id'])
                asset_object.tasks.set_mapped_score(task_name, task['type']['priority'])
        logger.info("Synchronizing Ended !")

        self._running.set(False)
        self._assets.touch()

    def run(self, button):
        import threading

        if button is self.CANCEL:
            return

        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker_assets = prod_tracker.get_assets()
        burrow_assets = self._assets.mapped_items()

        self._running.set(True)

        self._sync_process = threading.Thread(target=self.synchronize, args=[prod_tracker_assets])
        self._sync_process.start()

    def _fill_ui(self, ui):
        super(SyncWithProdTracker, self)._fill_ui(ui)
        prod_tracker = self.root().project().production_tracker_client(False)
        prod_tracker._fill_ui(ui)
        ui['icon'] = prod_tracker.ICON


class Assets(Tasks):

    TYPE = "Bank Production"

    settings = flow.Child(AssetsSettings)
    edit_settings = flow.Child(GoToSettings)
    add_task = copy_child(Tasks.add_task).ui(label="Add Asset")
    sync_with_prod_tracker = flow.Child(SyncWithProdTracker).ui(label="Synchronise With Prod Tracker")

    def available_task_types(self):
        return {
            PropTask.TYPE: PropTask,
            CharTask.TYPE: CharTask,
            SetTask.TYPE: SetTask,
            CamTask.TYPE: CamTask,
        }

    def get_settings(self):
        return self.settings

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            ui['expanded'] = True
            return

        asset_departments = (UserDepartments.MOD, UserDepartments.SHADING, UserDepartments.SETUP)
        ui['expanded'] = any(dpt in current_user['departments'] for dpt in asset_departments)
