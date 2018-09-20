import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.organ.file.reversion_file import ReversionFile
from smks_studio.flow.organ.action.edit_action import TextEditorsAction


class PythonScript(ReversionFile):

    ICON = 'python'

    edit = flow.Child(TextEditorsAction).ui(label='Open')

    def path_extension(self):
        return 'py'