# lib imports

import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor

from ..organ_procs.nuke.env import NukeEnv


class NukeEdit(EditAction):

    ICON = 'nuke10'

    EDITOR_NAME = 'Nuke'

    _script = flow.Parent()

    def _get_nuke_context_node(self):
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
    
    def _get_child_env(self, button):
        env = NukeEnv(os.environ.copy())
        
        context_node = self._get_nuke_context_node()
        env.set_context_oid(context_node.oid())
        
        project_tools_path = self._get_project_tools_path()
        env.set_project_nuke_tools_path(project_tools_path)
        
        return env.get_env()

    def _get_edited_path(self, button):
        return self._script.filename.get()

    def _get_executable(self, button):
        return NukeEnv.find_nuke_exe()

    def get_render_env(self):
        env = NukeEnv({})

        context_node = self._get_nuke_context_node()
        env.set_context_oid(context_node.oid())
        
        project_tools_path = self._get_project_tools_path()
        env.set_project_nuke_tools_path(project_tools_path)
        
        ret = env.get_env()
        ret['_SMKS_FOR_RENDER_ENV_'] = 'TRUE' # not used by nuke render but anyway...
        return ret


@ExtensionBasedEditAction.add_editor
class NukeEditor(AbstractEditor):
    
    LABEL = 'Nuke'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('nk',)

    def get_executable(self):
        return NukeEnv.find_nuke_exe()

    def _get_nuke_context_node(self, edited_object):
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

    def get_child_env(self):
        env = NukeEnv(os.environ.copy())

        script = self._action._get_edited_object()
        context_node = self._get_nuke_context_node(script)
        env.set_context_oid(context_node.oid())
        project_tools_path = self._get_project_tools_path(script)
        env.set_project_nuke_tools_path(project_tools_path)

        return env.get_env()
