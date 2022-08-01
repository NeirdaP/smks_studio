import os

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports

from smks_studio.flow.organ.task import Task
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.versioning import VersionHistoryEntry

from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, UseCurrentSceneAsWorkAction
)


class TaskUseCurrentSceneAsWorkAction(UseCurrentSceneAsWorkAction):

    _revision = flow.Parent(2)

    def get_work_scene(self):
        return self._revision._file


class MayaContextForRevision(MayaContext):

    _revision = flow.Parent()

    revision_date = flow.Computed().ui(editor="label", label="")
    use_current_scene_as_work = flow.Child(TaskUseCurrentSceneAsWorkAction)
    supa_save = flow.Child(MayaContext.supa_save.related_type).ui(hidden=True)

    def compute_child_value(self, child_value):
        import time
        if child_value is self.revision_date:
            self.revision_date.set("<h3>%s</h3>" % time.strftime("%a, %d %b %Y %H:%M:%S", time.localtime(self._revision.time.get())))
        else:
            super(MayaContextForRevision, self).compute_child_value(child_value)


class ShotMayaVersionHistoryEntry(VersionHistoryEntry):

    _file = flow.Parent(3)
    _maya_context = flow.Child(MayaContextForRevision)

    def get_context_node(self):
        return self._maya_context


class MayaShotTaskScene(MayaScene):
    
    _shot_task = flow.Parent()

    def version_entry_type(self):
        return ShotMayaVersionHistoryEntry

    def get_shot(self):
        return self._shot_task.shot

    def shot_basename(self):
        return self.get_shot().get_task_file_prefix()

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        
        task_name = self._shot_task.name()
        
        return self.shot_basename() + task_name+ext

    def get_environment_namespace(self):
        return self._shot_task.get_environment_namespace()
    
    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def get_on_validate_options(self):
        return self._shot_task.on_validate_options


class ShotTask(Task):

    shot = flow.Parent().ui(hidden=True)

    def get_shot(self):
        return self.shot

    def get_task(self):
        """
        for MayaContextTools
        """
        return self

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

    def on_maya_load(self):
        print("Nothing to do")

    def get_duration(self):
        return int(self.shot.montage.last.get() - self.shot.montage.first.get())

    def get_scene_range(self):
        montage = self.get_montage()
        return montage.get_scene_range()

    def get_range_with_preroll(self):
        return self.get_montage().get_range_with_preroll()

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_maya_settings_dict(self):
        settings = self.get_settings().get_maya_settings_dict()
        first, last = self.get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def get_image_settings(self):
        return self.get_settings().image

    def get_environment_namespace(self):
        return self.name().title()

    def get_montage(self):
        return self.shot.montage

    def get_shot(self):
        """
        :rtype: smks_studio.flow.organ.project.film.shot.Shot
        """
        return self.shot

    def is_workcase(self):
        return (
                self.shot.sequence.name() == 'SHD' or self.shot.sequence.name() == 'HAIR' or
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


