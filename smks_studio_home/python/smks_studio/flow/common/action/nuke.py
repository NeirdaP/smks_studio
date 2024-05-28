# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor
from .nuke_client_actions import NukeContextTools


class NukeEdit(EditAction):

    ICON = 'nuke'

    EDITOR_NAME = 'Nuke'
    ACCEPT_PULL = True

    _script = flow.Parent()

    @classmethod
    def get_default_executable(cls, button):
        return r"C:\software\TheFoundry\Nuke\10.5v5\Nuke10.5.exe"

    def _get_command_args(self, button):
        args = super(NukeEdit, self)._get_command_args(button)
        if logging.getLogger("kabaret.smks_studio").level == logging.DEBUG:
            args.insert(1, "-V")

        return args

    def _get_context_node(self, button):
        script_parent = self._script._mng.parent
        try:
            context_node = script_parent.get_nuke_context()
        except:
            import traceback

            logging.getLogger('kabaret.smks_studio.nuke').debug(
                'No nuke context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.nuke').debug('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
            context_node = script_parent
        return context_node

    def _get_edited_object(self):
        return self._script


class NukeXEdit(NukeEdit):
    ICON = 'nukex'

    _script = flow.Parent()

    def _get_command_args(self, button):
        command = super(NukeXEdit, self)._get_command_args(button)
        command.insert(1, "--nukex")
        return command


class NukePlayerContext(NukeContextTools):
    supa_save = flow.Child(flow.Object).ui(hidden=True)


class NukePlayer(NukeEdit):

    _parent = flow.Parent()
    _player_context = flow.Child(NukePlayerContext)

    def on_nuke_load(self):
        from smks_studio.flow.common.dcc_scripts.nuke.settings import set_ocio_config
        from smks_studio.flow.common.dcc_scripts.nuke import utils
        try:
            image_settings = self._parent.get_settings().image.as_dict()
        except AttributeError:
            return

        color_config = image_settings.get("ocio_config_file")
        if not color_config or not os.path.exists(color_config):
            return

        def init_read():
            current_node = utils.all_nodes('Read')
            if len(current_node) != 1:
                return
            utils.remove_on_create(init_read, node_type='Viewer')
            current_node = current_node[0]
            file = current_node['file'].getValue()
            range = current_node['first'].getValue(), current_node['last'].getValue()
            utils.clear_script()
            set_ocio_config(image_settings)
            utils.set_range(*range)
            set_ocio_config(image_settings)
            r = utils.create_read(file, range)
            utils.create_viewer('NukeViewer', r)
        utils.add_on_create(init_read, node_type='Viewer')

    def _get_context_node(self, button):
        return self._player_context

    def _get_edited_path(self, button):
        """
        :return: image path with frame pattern (C:/taxi.####.tif)
        """
        raise NotImplementedError()

    def get_frames_range(self):
        """
        :return: frames range as tuple (start: int, end: int)
        """
        raise NotImplementedError()

    def _get_command_args(self, button):
        filename = self._get_edited_path(button)
        executable = self._get_executable(button)
        command = [executable, "-F", "%s-%s" % self.get_frames_range(), "-v", filename.replace('\\', '/')] # -F is for indicating frame range and -v is for displaying an image in a viewer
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

            logging.getLogger('kabaret.smks_studio.nuke').debug(
                'No nuke context node found, using the scene parent...')
            logging.getLogger('kabaret.smks_studio.nuke').debug('\n'.join((
                '<<<<<-------',
                traceback.format_exc(),
                '>>>>>-------'
            )))
        return self._action._no_context

