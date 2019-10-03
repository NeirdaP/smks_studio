from __future__ import absolute_import
import os
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from ..action.krita import KritaEdit


class ReversionnedKritaEdit(KritaEdit):

    def run(self, button):
        object = self._get_edited_object()
        if not object.is_reversioned.get():
            self._get_edited_object().do_add_to_reversion()
        super(ReversionnedKritaEdit, self).run(button)


class KritaDocument(ReversionFile):
    ICON = 'krita'

    open = flow.Child(ReversionnedKritaEdit)

    def path_extension(self):
        return 'kra'

    def inputs(self):
        return []

    def output(self):
        return ''

    def get_image_settings(self):
        parent = self._mng.parent
        while parent is not None:
            try:
                return parent.get_image_settings()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        print "WARNING: There is no maya settings defined. Default settings will be used..."
        return self.root().project().admin.default_settings.image
