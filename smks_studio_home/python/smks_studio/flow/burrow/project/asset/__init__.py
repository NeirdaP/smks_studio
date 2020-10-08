# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksObject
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
    FOLDER = 'assets'
    TYPE = '%s Creation' % ASSET_TYPE

    tasks = flow.Child(AssetsTasks).ui(inline_view=True, default_height=150, expanded=True)

    def __init__(self, parent, name):
        from smks_studio.flow.common.file.maya import MayaScene
        from smks_studio.flow.common.file.blender import BlenderScene

        super(AssetTask, self).__init__(parent, name)
        if not self.tasks.mapped_names():
            task = self.tasks.add("Modeling", ProductTask)
            task.add_work_file("%s_Modeling" % self.name(), BlenderScene)
            task = self.tasks.add("Rigging", ProductTask)
            task.add_work_file("%s_Rigging" % self.name(), MayaScene)
            task = self.tasks.add("LookDev", ProductTask)
            task.add_work_file("%s_LookDev" % self.name(), BlenderScene)

    def path_dirname(self):
        return os.path.join(super(AssetTask, self).path_dirname(), self.FOLDER)

    def available_task_types(self):
        return {
            ProductTask.TYPE: ProductTask,
        }


class PropTask(AssetTask):
    ASSET_TYPE = 'Prop'
    FOLDER = 'PROPS'

    TYPE = '%s Creation' % ASSET_TYPE


class CharTask(AssetTask):
    ASSET_TYPE = 'Char'
    FOLDER = 'CHARS'

    TYPE = '%s Creation' % ASSET_TYPE


class SetTask(AssetTask):
    ASSET_TYPE = 'Set'
    FOLDER = 'SETS'

    TYPE = '%s Creation' % ASSET_TYPE


class CamTask(AssetTask):
    ASSET_TYPE = 'Cam'
    FOLDER = 'CAMS'

    TYPE = '%s Creation' % ASSET_TYPE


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


class Assets(Tasks):

    TYPE = "Bank Production"

    settings = flow.Child(AssetsSettings)
    edit_settings = flow.Child(GoToSettings)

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
