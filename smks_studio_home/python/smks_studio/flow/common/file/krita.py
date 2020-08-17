# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from .reversion_file import ReversionFile
from smks_studio.flow.common.action.krita import KritaEdit


class ReversionedKritaEdit(KritaEdit):

    def run(self, button):
        import threading
        object = self._get_edited_object()
        super(ReversionedKritaEdit, self).run(button)
        if not object.is_reversioned.get():
            threading.Timer(15, object.do_add_to_reversion).start()


class KritaDocument(ReversionFile):
    ICON = 'krita'

    open = flow.Child(ReversionedKritaEdit).ui(hidden=True)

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
        return self.root().project().admin.default_settings.image
