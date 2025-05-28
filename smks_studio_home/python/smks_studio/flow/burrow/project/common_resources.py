import os
import shutil

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksAction, SmksMap
from smks_studio.flow.burrow.project.hook import HookScriptsMap
from smks_studio.flow.common.file.file import Folder, File
from smks_studio.flow.common.file.json_file import JsonFile, JsonCommonResource
from smks_studio.flow.common.file.maya import MayaBinaryScene, MayaScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.substance import SubstanceCommonProject
from smks_kabaret.values.choices import SmksChoiceValue


class TexturesLib(Folder):
    """
    Textures folders
    # TODO: seems to be an ordinary folder but with the method add_file, we should move this method in Folder and
    # remove this class
    """

    files = flow.HashParam()

    def add_file(self, source_path, subfolder):
        destination_dir = os.path.join(self.path(), subfolder)
        try:
            os.makedirs(destination_dir)
        except OSError:
            pass
        basename = os.path.basename(source_path)
        destination = os.path.join(destination_dir, basename)
        shutil.copyfile(source_path, destination)

        # TODO: seems this line is not really necessary (files attributes is not used
        self.files.set_key(os.path.relpath(destination, self.path()), source_path)
        return destination


class AnimLib(Folder):
    """
    Folder for Studio lib, is this class relevant ? I don't think...
    """
    pass


class Library(SmksObject, FolderMixin):
    ICON = 'folder'
    textures_lib = flow.Child(TexturesLib)
    anim = flow.Child(AnimLib)


class MayaMissingActor(MayaBinaryScene):
    """
    Fake asset to represent assets which are not ready to be used in a shot scene
    """

    def path_dirname(self):
        return os.path.join(super(MayaMissingActor, self).path_dirname(), "actors")


class RemoveJsonAction(SmksAction):
    _json = flow.Parent()

    def run(self, button):
        if button == self.CANCEL:
            return
        self._json.remove()


class CommonResourceJsonFile(JsonFile):
    _map = flow.Parent()
    remove_action = flow.Child(RemoveJsonAction).ui(hidden=True).ui(label="remove")

    def remove(self):
        self._map.remove(self.name())


class MayaSceneAov(MayaScene):
    parent = flow.Parent()

    def path_dirname(self):
        return self.parent.path_dirname()


class SelectDefaultMap(SmksAction):
    ICON = 'check'

    render_setting = flow.Parent()
    render_settings_map = flow.Parent(2)

    def run(self, button):
        self.render_setting.is_default.set(True)
        self.render_settings_map.touch()
        return super(SelectDefaultMap, self).run(button)


class MayaAov(CommonResourceJsonFile):
    ICON = "maya"
    _aov_list = flow.Parent()  # type: MayaAovsMap
    maya_file = flow.Child(MayaSceneAov)
    is_default = flow.BoolParam().watched()

    change_to_default = flow.Child(SelectDefaultMap)

    def child_value_changed(self, child_value):
        if child_value.get():
            for aov in self._aov_list.mapped_items():
                if aov is not self:
                    aov.is_default.set(False)

    def path_dirname(self):
        path_dirname = super().path_dirname()
        path_dirname += "/{}".format(self.name())
        return path_dirname


class MayaRenderSettings(CommonResourceJsonFile):
    ICON = "maya"
    _aov_list = flow.Parent()  # type: MayaAovsMap
    is_default = flow.BoolParam().watched()

    change_to_default = flow.Child(SelectDefaultMap)

    def child_value_changed(self, child_value):
        if child_value.get():
            for aov in self._aov_list.mapped_items():
                if aov is not self:
                    aov.is_default.set(False)


class JsonMap(SmksMap, FolderMixin):

    @classmethod
    def mapped_type(cls):
        return JsonCommonResource

    def columns(self):
        return["Name", "Description", "Default"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Description"] = item.get_description() or "No description"
        row["Default"] = ""

    def _fill_row_style(self, style, item, row):
        if item.is_default.get():
            style["Default_icon"] = ("icons.flow", "check")


class MayaRenderSettingsMap(JsonMap):
    ICON = "maya"

    @classmethod
    def mapped_type(cls):
        return MayaRenderSettings

    def get_default(self):
        for i in self.mapped_items():
            if i.is_default.get():
                return i


class DropMayaAov(flow.ConnectAction):
    _aovs_map = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, MayaAov) and not o.oid().startswith(self._aovs_map.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return "Add {}".format(', '.join(labels))

    def run(self, objects, urls):
        for o in objects:
            if not o.oid().startswith(self._aovs_map.oid()):
                new_aov = self._aovs_map.add(o.name())
                new_aov.add_to_versioning()
                shutil.copyfile(o.get_direct_read_path(), new_aov.get_direct_write_path())
                new_aov.do_publish("", True)
        self._aovs_map.touch()


class MayaAovsMap(SmksMap, FolderMixin):
    ICON = "maya"

    _drop_aov = flow.Child(DropMayaAov)

    @classmethod
    def mapped_type(cls):
        return MayaAov

    def columns(self):
        return["Name", "Description", "Default"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Description"] = item.get_description() or "No description"
        row["Default"] = ""

    def _fill_row_style(self, style, item, row):
        if item.is_default.get():
            style['Default_icon'] = ('icons.flow', 'check')

    def get_default(self):
        for i in self.mapped_items():
            if i.is_default.get():
                return i


class AovLibraryDummy(SmksObject):
    pass


class RenderSettingsDummy(SmksObject):
    pass


class SubstanceExportPreset(File):
    ICON = 'file'

    def path_extension(self):
        return 'spexp'


class ProjectChoices(SmksChoiceValue):
    def choices(self):
        projects_names = [name for name, info in self.root().session().get_actor("Flow").get_projects_info()]
        print(projects_names)
        return projects_names


class ShowCopyCommonResourcesAction(SmksAction):
    project_choices = flow.Param([], ProjectChoices)

    def run(self, button):
        from smks_studio.flow.burrow.project.copy_common_resources import CopyCommonResources
        if button == self.CANCEL:
            return
        main_window = self.root().session().get_main_window()
        self.window = CopyCommonResources(self.root().project(), main_window)
        self.window.show()


class CommonResources(SmksObject, FolderMixin):
    ICON = 'bank'
    copy = flow.Child(ShowCopyCommonResourcesAction)
    with flow.group("Shading"):
        texturing_base_file = flow.Child(SubstanceCommonProject)
        substance_export_preset = flow.Child(SubstanceExportPreset)

    with flow.group("Lighting"):
        aov_library = flow.Child(AovLibraryDummy).injectable(False)
        render_settings = flow.Child(RenderSettingsDummy).injectable(False)
        render_layers_library = flow.Child(RenderSettingsDummy).injectable(False)
        render_layers = flow.Child(JsonCommonResource).ui(hidden=True)

    with flow.group("Actors"):
        maya_missing_actor = flow.Child(MayaMissingActor).ui(hidden=True)

    with flow.group("Scripts"):
        hook_scripts = flow.Child(HookScriptsMap).ui(expanded=True)

    library = flow.Child(Library)

    def _injection_provider(self, slot_name, default_type):
        render_software = self.root().project().settings.rendering.render_software
        class_dict = {
            render_software.MAYA: {
                "aov_library": MayaAovsMap,
                "render_settings": MayaRenderSettingsMap
            }
        }
        software_dict = class_dict[render_software.get()]
        if default_type is AovLibraryDummy:
            return software_dict["aov_library"]
        if default_type is RenderSettingsDummy:
            return software_dict["render_settings"]

    def path_basename(self):
        return super(CommonResources, self).path_basename().upper()

    def publish_all(self, message, also_validate=False):
        from smks_studio.flow.common.file.file import Versionable

        for child in self._relations:
            if not isinstance(child, flow.Child):
                continue
            if issubclass(child.related_type, Versionable):
                file = getattr(self, child.name)
                if not file.is_versioned() or file.can_publish()[0]:
                    file.do_publish(message, also_validate)
                    file.touch()

    def get_anim_bank_folder_path(self, create=True):
        path = self.library.anim.path()
        if create:
            try:
                os.makedirs(path)
            except OSError:
                pass
        return path
