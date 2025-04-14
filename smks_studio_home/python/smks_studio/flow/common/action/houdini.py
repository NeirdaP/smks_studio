import os
import logging
from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.action.edit_action import EditAction


class HoudiniEdit(EditAction):

    ICON = 'houdini'

    EDITOR_NAME = 'Houdini'
    ACCEPT_PULL = True

    _scene = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return r"C:\software\SideEffectsSoftware\houdini\17.5.460\bin"

    def _get_context_node(self, button):
        try:
            return self._scene.get_context_node()
        except:
            # old policy was to store the houdini context in the scene parent
            # let's try that...
            pass

        scene_parent = self._scene._mng.parent
        try:
            context_node = scene_parent.get_context_node()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.houdini').debug(
                'No houdini context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.houdini').debug('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = scene_parent
        return context_node

    def _get_edited_object(self):
        return self._scene

