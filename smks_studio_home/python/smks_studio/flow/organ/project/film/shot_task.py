import os

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports

from smks_studio.flow.organ.task import Task
from ...file.maya import MayaScene, MayaEdit


class MayaShotTaskScene(MayaScene):
    
    _shot_task = flow.Parent()

    maya_edit = flow.Child(MayaEdit).ui(label='Open in Maya')
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        
        task_name = self._shot_task.name()
        
        shot = self._shot_task.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-'+task_name+ext 


class ShotTask(Task):
    
    shot = flow.Parent()

    def get_settings(self):
        return self.shot.get_settings()

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_image_settings(self):
        return self.get_settings().image

    def env_namespace(self):
        return self.name().title()
