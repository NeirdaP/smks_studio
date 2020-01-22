import os

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports

from smks_studio.flow.organ.task import Task
from ...file.maya import MayaScene
from ...action.maya_client_actions import UseCurrentSceneAsWorkAction
from ...file.reversion_file import ReVersionHistoryEntry


class ShotReVersionHistoryEntry(ReVersionHistoryEntry):

    _file = flow.Parent(3)

    def get_maya_context(self):
        return self._file.get_maya_context_for_revision()


class TaskUseCurrentSceneAsWorkAction(UseCurrentSceneAsWorkAction):

    _scene = flow.Parent(2)

    def get_work_scene(self):
        return self._scene


class MayaContextForRevision(flow.Object):

    use_current_scene_as_work = flow.Child(TaskUseCurrentSceneAsWorkAction)


class MayaShotTaskScene(MayaScene):
    
    _shot_task = flow.Parent()
    _maya_revision_context = flow.Child(MayaContextForRevision)

    def version_entry_type(self):
        return ShotReVersionHistoryEntry

    def get_maya_context_for_revision(self):
        return self._maya_revision_context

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

    def get_environment_namespace(self):
        return self._shot_task.env_namespace()
    
    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def get_on_validate_options(self):
        return self._shot_task.on_validate_options


class ShotTask(Task):
    
    shot = flow.Parent()

    def get_film_seq_shot_dept(self):
        shot = self.shot
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name, seq_name, shot_name, self.__class__.__name__

    def get_settings(self):
        return self.shot.get_settings()

    def get_duration(self):
        return int(self.shot.montage.last.get() - self.shot.montage.first.get())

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

    def get_montage(self):
        return self.shot.montage

    def is_workcase(self):
        return (
                self.shot.sequence.name() == 'SHD' or
                'Cases' in self.shot.sequence.film.name()
        )

    def get_case_asset(self):
        if not self.is_workcase():
            return None

        shot = self.shot
        casting = shot.casting
        for name in casting.mapped_names():
            casted_item = casting.get_mapped(name)
            asset = casted_item.asset.get()
            if asset.name() == shot.name():
                return asset
        default_bank = self.root().project().banks.get_default_bank()
        try:
            return default_bank.assets.get_mapped(self.shot.name())
        except (flow.MissingChildError, flow.MappedNameError):
            raise Exception('Could not find asset of Work Case :/')
