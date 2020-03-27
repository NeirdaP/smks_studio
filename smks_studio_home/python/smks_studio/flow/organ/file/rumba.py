from __future__ import absolute_import
import logging
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from ..action.rumba import RumbaEdit


class RumbaNode(ReversionFile):
    ICON = 'rumba'

    rumba_edit = flow.Child(RumbaEdit).ui(label='Open in Rumba').ui(hidden=True)

    def path_extension(self):
        return 'rumbanode'


class RumbaScene(ReversionFile):
    ICON = 'rumba'

    rumba_edit = flow.Child(RumbaEdit).ui(label='Open in Rumba').ui(hidden=True)

    def path_extension(self):
        return 'rumba'
