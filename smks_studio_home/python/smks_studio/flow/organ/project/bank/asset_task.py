'''



'''

# lib imports
import kabaret.flow2 as flow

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

class AssetTask(Task):
    
    asset = flow.Parent()
    
    #transfered to (some) subclasses: scene  = flow.Child(MayaTaskScene)
