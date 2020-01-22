# lib imports
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.vrak import VrakStage
from ...file.alembic import AlembicArchive
from ...file.maya import MayaScene
from ...file.reversion_file import ReversionFolder
from ...task import Task


class CastedTask(Task):
    
    _casting_item = flow.Parent()
    casting = flow.Parent(2)
    shot = flow.Parent(3)
    
    def _get_path_folder_object(self):
        return self.shot

    def path_dirname(self):
        return os.path.join(
            super(CastedTask, self).path_dirname(),
            'casted',
            super(CastedTask, self).path_basename(),
        )
    
    def path_basename(self):
        return self._casting_item.namespace.get()

    def on_validate(self, rvs_file):
        raise Exception('on_validate not implemented for CastedTask %r' % (self,))

    def get_settings(self):
        return self.shot.get_settings()

    def get_casting(self):
        return self.shot.casting

    def get_montage(self):
        return self.shot.montage

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_maya_settings_dict(self):
        settings = self.shot.get_settings().get_maya_settings_dict()
        montage = self.shot.montage
        first = montage.first.get()
        last = montage.last.get()
        settings["start"] = first
        settings["end"] = last
        return settings

    def get_image_settings(self):
        return self.get_settings().image

    def env_namespace(self):
        return self.name().title()


def get_casted_path_basename(Object):
    ext = Object.path_extension()
    ext = ext and ('.'+ext) or ''
    
    asset_namespace = Object._casted_asset_task._casting_item.namespace.get()
    task_name = Object._casted_asset_task.name()
    
    shot = Object._casted_asset_task.shot
    seq = shot.sequence
    film = seq.film
    
    shot_name = shot.name()
    seq_name = seq.name()
    film_name = film.name()
    
    return film_name+'_'+seq_name+'_'+shot_name+'-'+asset_namespace+'_'+task_name+'-'+Object.name()+ext 
    
class CastedTaskVrakStage(VrakStage):

    _casted_asset_task = flow.Parent()

    def path_basename(self):
        return get_casted_path_basename(self)

class CastedTaskAlembicArchive(AlembicArchive):
    
    _casted_asset_task = flow.Parent()
    
    def path_basename(self):
        return get_casted_path_basename(self)


class CastedTaskMayaScene(MayaScene):

    _casted_asset_task = flow.Parent()

    def path_basename(self):
        return get_casted_path_basename(self)

    def get_environment_namespace(self):
        return self._casted_asset_task.env_namespace()


class CastedTaskFolder(ReversionFolder):
    
    _casted_asset_task = flow.Parent()

    # def _get_path_folder_object(self):
    #     return self.hair_task
    
    def path_basename(self):
        return get_casted_path_basename(self)
