import kabaret.flow as flow

# smks_studio.flow.organ imports

from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.file.file import File


class MayaFBXEdit(MayaEdit):

    def _get_command_args(self, button):
        # skip the edited filename, we just open a maya in our context...
        executable = self._get_executable(button)
        return [executable]


class LoadFBXAction(flow.Action):
    _archive = flow.Parent(2)

    @classmethod
    def load_fbx(cls, path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.utils import print_message
        maya_utils.import_file(path, None, messager=print_message)

    def needs_dialog(self):
        return False

    def run(self, button):
        path = self._archive.path()
        LoadFBXAction.load_fbx(path)
        return self.get_result()


class FBXMayaContext(MayaContext):
    _archive = flow.Parent()

    load_fbx = flow.Child(LoadFBXAction)

    def on_maya_load(self):
        path = self._archive.path()
        LoadFBXAction.load_fbx(path)


class FBXScene(File):
    ICON = 'fbx'

    maya = flow.Child(MayaFBXEdit).ui(label='Open with Maya')
    _maya_context = flow.Child(FBXMayaContext)

    def get_context_node(self):
        return self._maya_context

    def path_extension(self):
        return 'fbx'
