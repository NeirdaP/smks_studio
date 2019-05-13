import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class MayaEdit(EditAction):

    ICON = 'maya'

    EDITOR_NAME = 'Maya'

    _scene = flow.Parent()
    _task = flow.Parent(2)

    def _get_context_node(self, button):
        try:
            return self._scene.get_maya_context()
        except:
            # old policy was to store the maya context in the scene parent
            # let's try that...
            pass

        scene_parent = self._scene._mng.parent
        try:
            context_node = scene_parent.get_maya_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.maya').debug('No _maya_context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.maya').debug('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = scene_parent
        return context_node
    
    def _get_edited_path(self, button):
        return self._scene.filename.get()

    def _get_edited_object(self):
        return self._scene

    def get_maya_settings(self):
        parent = self._mng.parent
        while parent:
            try:
                return parent.get_maya_settings()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        logging.getLogger('kabaret.organ.maya').warning("There is no maya settings defined. Default settings will be used...")
        return self.root().project().get_default_settings().maya

    def _get_child_env(self, button):
        namespace = self.EDITOR_NAME
        if self._task.env_namespace():
            namespace = (self.EDITOR_NAME, self._task.env_namespace())
        env = self.root().project().get_environment(namespace)
        if env:
            return env.get_env(os.environ.copy(), self._get_context_node(button))
        return super(MayaEdit, self)._get_child_env(button)

    def get_render_env(self):
        namespace = self.EDITOR_NAME
        if self._task.env_namespace():
            namespace = (self.EDITOR_NAME, self._task.env_namespace())
        env = self.root().project().get_environment(namespace)
        if env:
            result = env.get_env(os.environ.copy(), self._get_context_node(''))
            result['_SMKS_FOR_RENDER_ENV_'] = 'True'
            return result
        return super(MayaEdit, self).get_render_env()


@ExtensionBasedEditAction.add_editor
class MayaEditor(AbstractEditor):
    
    LABEL = 'Maya'
    EDITOR_NAME = 'Maya'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ('ma', 'mb')

    def _get_context_node(self, edited_object):
        parent = edited_object._mng.parent
        try:
            context_node = parent.get_maya_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.maya').debug('No Maya context found for %s<%r>'
                                                                  % (edited_object.name(), edited_object))
            context_node = self._action._no_context
        return context_node

    def get_maya_settings(self, edited_object):
        parent = edited_object._mng.parent
        while parent:
            try:
                return parent.get_maya_settings()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        logging.getLogger('kabaret.organ.maya').warning("There is no maya settings defined. Default settings will be used...")
        return self._project.get_default_settings().maya
