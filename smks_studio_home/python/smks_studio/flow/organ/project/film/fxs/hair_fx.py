import os

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction, SmksMap

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.project.film.casting import FXCasting

from smks_studio.flow.organ.project.film.anim import ShowPlayBlastManager

from .fx_task import FXTask
from .hair_scene import HairScene, InitHairSceneGroup, HairSceneTools
from .hair_export import HairCacheFolder, BakeHairGroup


class OnValidateParams(SmksObject):
    ICON = 'rvs_valid'

    bake_hair = flow.Param(False).ui(editor='bool')


class OnValidateCacheParams(SmksObject):
    ICON = 'rvs_valid'

    cook = flow.Param(False).ui(editor='bool')


class InitializeHairAction(SmksAction):

    _hair = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        path = self._hair.scene.path()
        if not os.path.isfile(path):
            self.message.set("Initialize hair (%s):" % path)
        else:
            self.message.set("<font color='orange'><b>Warning the hair scene already exists<b/><font/>,"
                             " you are going to reset %s:" % path)
        return super(InitializeHairAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        return self._hair.initialize_hair.submit.run('')


class HairFX(FXTask):
    initialize_hair = flow.Child(InitializeHairAction).ui(label="Init Hair")
    initialize_scene = flow.Child(InitHairSceneGroup).ui(hidden=True)
    scene = flow.Child(HairScene)
    maya_tools = flow.Child(HairSceneTools).ui(hidden=True)
    on_validate_options = flow.Child(OnValidateParams)

    bake_hair = flow.Child(BakeHairGroup)
    hair_cache = flow.Child(HairCacheFolder)
    on_validate_cache_options = flow.Child(OnValidateCacheParams)

    def get_maya_context(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            self.bake_hair.submit.run_after_hair_scene_validation()


class AddHairAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    hair_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.hair_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddHairAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.hair_name.get())
        self._map.touch()


class HairFXMap(SmksMap, FolderMixin):
    ICON = 'hair'

    add_hair = flow.Child(AddHairAction)

    @classmethod
    def mapped_type(cls):
        return HairFX
