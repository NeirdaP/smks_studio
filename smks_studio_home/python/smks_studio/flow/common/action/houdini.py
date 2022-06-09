import os
import logging
from kabaret import flow
from smks_kabaret.flow.action import SmksAction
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


class SupaSaveAction(SmksAction):
    """
    Action that saves the houdini scene and publish the scene (and validate if the param is True)
    """
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    publish_message = flow.Param('')
    validate = flow.Param(True).ui(editor='bool')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Publish', 'Cancel']

    def get_work_file(self):
        """
        Try to get the working file with Burrow's nomenclature
        :return: The working file
        """
        try:
            work_file = self._work.file
        except AttributeError:
            logger = logging.getLogger('kabaret.smks_studio.blender')
            logger.info("No work file has been founded in {}, are you out of the pipeline ?", self._work)
        else:
            return work_file

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.blender import utils

        if button == "Cancel":
            return

        if self.publish_message.get() == '':
            logger = logging.getLogger('kabaret.smks_studio.blender')
            logger.info("You need to write a publish message to publish")
            return

        work_file = self.get_work_file()
        try:
            work_file_path = work_file.working_path()
        except AttributeError:
            logger = logging.getLogger('kabaret.smks_studio.blender')
            logger.info("No working path has been founded")
        else:
            utils.save_scene(filepath=work_file_path)
            work_file.do_publish(publish_message=self.publish_message.get(), also_validate=self.validate.get())
            self._work.touch()
