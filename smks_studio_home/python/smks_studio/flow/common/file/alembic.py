# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
    
from smks_studio.flow.common.action.alembic import AlembitchEdit
from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.file.file import File


class MayaAlembicEdit(MayaEdit):
    
    def _get_command_args(self, button):
        # skip the edited filename, we just open a maya in our context... 
        executable = self._get_executable(button)
        return [executable]


class LoadAlembicAction(flow.Action):
    
    _archive = flow.Parent(2)

    @classmethod
    def load_alembic(cls, path):
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_utils
        from smks_studio.flow.organ.organ_procs.assets import print_message
        maya_utils.import_alembic_cache(path, None, '', print_message)

    def needs_dialog(self):
        return False
    
    def run(self, button):
        path = self._archive.path()
        LoadAlembicAction.load_alembic(path)
        return self.get_result()


class AlembicMayaContext(MayaContext):

    _archive = flow.Parent()

    load_alembic = flow.Child(LoadAlembicAction)

    def on_maya_load(self):
        path = self._archive.path()
        LoadAlembicAction.load_alembic(path)

    
class AlembicArchive(File):

    ICON = 'alembic'

    alembitch = flow.Child(AlembitchEdit).ui(label='Play in Alembitch', hidden=True)
    
    maya = flow.Child(MayaAlembicEdit).ui(label='Open with Maya')
    _maya_context = flow.Child(AlembicMayaContext)
    
    def get_maya_context(self):
        return self._maya_context
    
    def path_extension(self):
        return 'abc'
