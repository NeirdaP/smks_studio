# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.blender import BlenderEdit, BABBlenderEdit
from smks_studio.flow.common.file.file import File


class BlenderScene(File):

    ICON = 'blender'

    blender_edit = flow.Child(BlenderEdit).ui(label='Open in Blender')

    def path_extension(self):
        return 'blend'

    def get_edit_action(self):
        return self.blender_edit


class BlenderBAB(BlenderScene):

    blender_edit = flow.Child(BABBlenderEdit).ui(label='Open in Blender').ui(hidden=True)

