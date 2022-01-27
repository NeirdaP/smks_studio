# lib imports
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.file.vrak import VrakStage
from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.common.file.maya import MayaScene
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

    def get_environment_namespace(self):
        return self.name().title()


def get_casted_path_basename(file_object):
    from .shot import Shot

    ext = file_object.path_extension()
    ext = ext and ('.'+ext) or ''

    parent = file_object._casted_asset_task.shot

    if isinstance(parent, Shot):
        parent_name = parent.sequence.name() + '_' + parent.name()
        film_name = parent.sequence.film.name()
    else:
        parent_name = parent.name()
        film_name = parent.film.name()
    
    return "%s_%s_%s%s" % (film_name, parent_name, file_object.name(), ext)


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
        return self._casted_asset_task.get_environment_namespace()


class CastedTaskFolder(Folder):
    
    _casted_asset_task = flow.Parent()

    # def _get_path_folder_object(self):
    #     return self.hair_task
    
    def path_basename(self):
        return get_casted_path_basename(self)
