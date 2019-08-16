# lib imports

import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class NukeEdit(EditAction):

    ICON = 'nuke'

    EDITOR_NAME = 'Nuke'

    _script = flow.Parent()

    def _get_context_node(self, button):
        script_parent = self._script._mng.parent
        try:
            context_node = script_parent.get_nuke_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.nuke').warning(
                'No nuke context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.nuke').warning('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = script_parent
        return context_node
    
    def _get_project_tools_path(self):
        project = self.root().project()
        return project.get_nuke_project_tools_path()

    def _get_edited_object(self):
        return self._script


class NukeXEdit(NukeEdit):
    ICON = 'nukex'

    EDITOR_NAME = 'Nuke'

    _script = flow.Parent()

    def _get_command_args(self, button):
        command = super(NukeXEdit, self)._get_command_args(button)
        command.insert(1, "--nukex")
        return command


@ExtensionBasedEditAction.add_editor
class NukeEditor(AbstractEditor):
    
    LABEL = 'Nuke'
    EDITOR_NAME = 'Nuke'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('nk',)

    def _get_context_node(self, edited_object):
        parent = edited_object._mng.parent
        try:
            context_node = parent.get_nuke_context()
            return context_node
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.nuke').warning(
                'No nuke context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.nuke').warning('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
        return self._action._no_context

    def _get_project_tools_path(self, edited_object):
        project = edited_object.root().project()
        return project.get_nuke_project_tools_path()
