'''



'''

# lib imports
import kabaret.flow as flow

# smks_studio.flow.organ imports

from ...task import Task
from ...file.maya import MayaScene


class MayaTaskScene(MayaScene):
    
    _asset_task = flow.Parent()
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = self._asset_task.name()
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext

    def get_environment_namespace(self):
        return self._asset_task.env_namespace()




class AssetTask(Task):
    
    asset = flow.Parent()

    def get_settings(self):
        return self.asset.get_settings()
    
    def get_maya_settings(self):
        return self.get_settings().maya

    def get_image_settings(self):
        return self.get_settings().image

    def env_namespace(self):
        return self.name().title()

    def get_library(self):
        return self.asset.get_library()

    def env_namespace(self):
        return self.name().title()

    def get_library(self):
        return self.asset.get_library()

    def env_namespace(self):
        return self.name().title()

