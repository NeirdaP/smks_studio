from __future__ import absolute_import
import logging
import os

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from ..action.blender import BlenderEdit, BABBlenderEdit


class BlenderScene(ReversionFile):

    ICON = 'blender'

    blender_edit = flow.Child(BlenderEdit).ui(label='Open in Blender').ui(hidden=True)

    def path_extension(self):
        return 'blend'


class BlenderBAB(BlenderScene):

    blender_edit = flow.Child(BABBlenderEdit).ui(label='Open in Blender').ui(hidden=True)

