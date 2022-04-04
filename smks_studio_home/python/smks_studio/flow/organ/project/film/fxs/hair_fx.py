import os

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction, SmksMap
from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.common.file.path import FolderMixin

from .fx_task import FXTask
from .hair_scene import HairScene, InitHairSceneGroup, HairSceneTools
from .hair_export import HairCacheFolder, BakeHairGroup
from ...prod.blast import OrganPlayBlastGroup


class OnValidateParams(SmksObject):
    ICON = 'rvs_valid'

    auto_bake = flow.Param(True).ui(editor='bool')
    reinit_casting_stage = flow.Param(False).ui(editor='bool')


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
                             " you are going to reset %s:" % os.path.basename(path))
        return super(InitializeHairAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        return self._hair.initialize_scene.submit.run('')


class BakeHairAction(SmksAction):

    _hair = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        path = self._hair.hair_cache.path()
        self.message.set("Bake hair into (%s):" % path)
        return super(BakeHairAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        return self._hair.bake_hair.submit.run('')


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _hair = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._hair.scene.maya_edit)


class HairPlayBlastGroup(OrganPlayBlastGroup):

    def get_scene(self):
        return self._task.scene


class HairFX(FXTask):
    initialize_hair_action = flow.Child(InitializeHairAction).ui(label="Init Hair")
    initialize_scene = flow.Child(InitHairSceneGroup).ui(hidden=True)
    open_hair = flow.Child(OpenSceneAction).ui(hidden=True)

    scene = flow.Child(HairScene)  # type: HairScene
    maya_tools = flow.Child(HairSceneTools).ui(hidden=True)

    blast = flow.Child(HairPlayBlastGroup)  # type: HairPlayBlastGroup
    bake_action = flow.Child(BakeHairAction).ui(label="Bake Hair")
    bake_hair = flow.Child(BakeHairGroup).ui(hidden=True)
    hair_cache = flow.Child(HairCacheFolder)  # type: HairCacheFolder
    on_validate_options = flow.Child(OnValidateParams)  # type: OnValidateParams

    def get_context_node(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        if rvs_file == self.scene and self.on_validate_options.auto_bake.get():
            self.bake_hair.submit.run_after_hair_scene_validation()
        if rvs_file == self.hair_cache:
            self.active.set(True)
            if self.on_validate_options.reinit_casting_stage.get():
                self.shot.lighting.reinit_casting_stage()

    def get_shad_hair_stages(self):
        if not self.active.get():
            return []
        hair_cache_stage = self.hair_cache.get_VALID_vrak_filename()
        return [hair_cache_stage]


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

    add_hair = flow.Child(AddHairAction)  # type: AddHairAction

    @classmethod
    def mapped_type(cls):
        return HairFX
