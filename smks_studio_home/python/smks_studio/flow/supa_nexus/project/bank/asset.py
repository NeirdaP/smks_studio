# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from smks_studio.flow.supa_nexus.dpa.task.tasks import TasksGroupTask
from smks_studio.flow.supa_nexus.dpa.task import ProductTask


class AssetTask(TasksGroupTask):

    ASSET_TYPE = 'Asset'
    TYPE = '%s Creation' % ASSET_TYPE

    def __init__(self, parent, name):
        super(AssetTask, self).__init__(parent, name)
        if not self.tasks.mapped_names():
            task = self.tasks.add("Mod", ProductTask)
            task = self.tasks.add("Setup", ProductTask)
            task = self.tasks.add("LookDev", ProductTask)

    def path_dirname(self):
        return os.path.join(super(AssetTask, self).path_dirname(), self.ASSET_TYPE + 's')

    def available_task_types(self):
        return {
            ProductTask.TYPE: ProductTask,
        }


class PropTask(AssetTask):
    ASSET_TYPE = 'Prop'
    TYPE = '%s Creation' % ASSET_TYPE


class CharTask(AssetTask):
    ASSET_TYPE = 'Char'
    TYPE = '%s Creation' % ASSET_TYPE


class SetTask(AssetTask):
    ASSET_TYPE = 'Set'
    TYPE = '%s Creation' % ASSET_TYPE


class CamTask(AssetTask):
    ASSET_TYPE = 'Cam'
    TYPE = '%s Creation' % ASSET_TYPE
