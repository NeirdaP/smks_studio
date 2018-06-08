# lib imports

import kabaret.flow2 as flow

# smks_studio.flow.organ imports
    
from .reversion_file import ReversionFile
from ..action.alembic import AlembitchEdit
from ..action.maya import MayaEdit


class MayaAlembicEdit(MayaEdit):
    
    def _get_command_args(self, button):
        # skip the edited filename, we just open a maya in our context... 
        executable = self._get_executable(button)
        return [executable]


class LoadAlembicAction(flow.Action):
    
    _archive = flow.Parent(2)

    @classmethod
    def load_alembic(cls, path):
        import maya.cmds
        maya.cmds.AbcImport(path, mode="import", fitTimeRange=True, setToStartFrame=True)

    def needs_dialog(self):
        return False
    
    def run(self, button):
        path = self._archive.get_direct_read_path()
        LoadAlembicAction.load_alembic(path)
        return self.get_result()
    
class MayaContext(flow.Object):
    
    load_alembic = flow.Child(LoadAlembicAction)
    
class AlembicArchive(ReversionFile):

    ICON = 'alembic'

    alembitch = flow.Child(AlembitchEdit).ui(label='Play in Alembitch')
    
    maya = flow.Child(MayaAlembicEdit).ui(label='Open with Maya')
    _maya_context = flow.Child(MayaContext)
    
    def get_maya_context(self):
        return self._maya_context
    
    def path_extension(self):
        return 'abc'

    def get_direct_read_path(self):
        # Return the VALID version in repository:
        return self.get_version_path(version='VALID', in_repo=True)
    
    def get_future_direct_write_path(self):
        '''same as get_direct_write_path() but does not prepare the path to be writable.'''
        return self.get_version_path(version='WORK', in_repo=True)
    
    def get_direct_write_path(self):
        # ensure exists and is reversionned:
        self.do_add_to_reversion()
        print('------------ -> WAIT ONE FUKCING SECOND FOR THE SERVER TO AKNOWLEDGE !!!')
        import time
        time.sleep(1)

        # Truncate the file to create a WORK revision (this also assert we have or can obtain the rvs lock)
        with open(self.path(), 'w'):
            pass

        # Return the WORK version in repository:
        write_path = self.get_version_path(version='WORK', in_repo=True)
        return write_path
