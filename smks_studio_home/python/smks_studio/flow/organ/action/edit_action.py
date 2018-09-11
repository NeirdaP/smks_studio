# lib imports

import os
import logging
import subprocess

import kabaret.flow as flow


class EditAction(flow.Action):
    TRACK_PROCESS = True
    EDITOR_NAME = 'Editor'

    def __init__(self, parent, name):
        super(EditAction, self).__init__(parent, name)
        self.popen = None

    def _get_edited_object(self):
        raise NotImplementedError()

    def _get_edited_path(self, button):
        raise NotImplementedError('%s: %s' % (self.__class__.__mro__, self.oid()))

    def _get_executable(self, button):
        raise NotImplementedError()

    def _get_command_args(self, button):
        '''
        Subclasses may return None here to cancel the command.
        '''
        filename = self._get_edited_path(button)
        executable = self._get_executable(button)
#        if len(filename) > 256 and not filename.startswith('\\\\?\\'):
#            filename = '\\\\?\\' + filename
        return [executable, filename]

    def _get_child_env(self, button):
        return os.environ.copy()

    def is_running(self):
        if self.popen is None:
            return False

        if self.popen.poll() is not None:
            return False

        return True

    def get_buttons(self):
        if self.is_running():
            self.message.set('%s is already open.' % (self.EDITOR_NAME,))
            return ['Open another one...']
        else:
            return []

    def needs_dialog(self):
        if self.is_running():
            return True
        else:
            return False

    def run(self, button):
        if self.is_running():
            if button != 'Open another one...':
                self.message.set(self.message.get() + '!!')
                return
        self.message.set('Running the %s.' % (self.EDITOR_NAME,))

        command_args = self._get_command_args(button)
        if command_args is None:
            return
        env = self._get_child_env(button)

        logging.getLogger('kabaret.smks_studio.organ').debug('\n'.join((
            '',
            '-------------------',
            str(command_args),
            '-------------------'
        )))
        popen = subprocess.Popen(command_args, env=env)
        if self.TRACK_PROCESS:
            self.popen = popen


class AbstractEditor(object):
    LABEL = '!!!Abstract Editor!!!'

    @classmethod
    def accepts_extension(cls, extension):
        return True

    def __init__(self, filename, action):
        super(AbstractEditor, self).__init__()
        self._filename = filename
        self._action = action

    def get_executable(self):
        raise NotImplementedError()

    def get_command_args(self):
        return [self.get_executable(), self._filename]

    def get_child_env(self):
        return os.environ.copy()


class DefaultEditor(AbstractEditor):
    LABEL = 'Open with Explorer'

    def get_executable(self):
        return 'explorer.exe'


class NoContextView(flow.Object):

    warn_label = flow.Label("No Kabaret Context found :( ...")


class ExtensionBasedEditAction(EditAction):

    _DEFAULT_EDITORS = [DefaultEditor]
    _EDITORS = []

    _file = flow.Parent()
    _no_context = flow.Child(NoContextView)

    @classmethod
    def add_editor(cls, editor_type):
        '''
        Can be used as a class decorator.
        '''
        if editor_type in cls._EDITORS:
            return
        cls._EDITORS.append(editor_type)
        return editor_type

    def __init__(self, parent, name):
        super(ExtensionBasedEditAction, self).__init__(parent, name)
        self._cancel_buttons = ['Ok :/']

    def _get_edited_object(self):
        return self._file

    def _get_edited_path(self, button):
        path = self._file.filename.get()
        return path.replace('/', '\\')

    def _get_editor_types(self, filename):
        ext = filename.rsplit('.', 1)[-1]
        editors = [editor for editor in self._EDITORS if editor.accepts_extension(ext)]
        if not editors:
            editors = self._DEFAULT_EDITORS
        return editors

    def _get_editor_type(self, button):
        for editor_type in self._EDITORS + self._DEFAULT_EDITORS:
            if editor_type.LABEL == button:
                return editor_type
        return None

    def _get_editor(self, button):
        editor_type = self._get_editor_type(button)
        return editor_type and editor_type(self._get_edited_path(button), self) or None

    def _get_command_args(self, button):
        editor = self._get_editor(button)
        return editor.get_command_args()

    def _get_child_env(self, button):
        editor = self._get_editor(button)
        return editor.get_child_env()

    def get_buttons(self):
        path = self._get_edited_path(None)
        if path is None:
            self.message.set('Sorry, no filename defined.')
            return self._cancel_buttons
        else:
            self.message.set('Choose an editor for %s' % (os.path.basename(path),))
            return [editor.LABEL for editor in self._get_editor_types(path)]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button in self._cancel_buttons:
            return
        super(ExtensionBasedEditAction, self).run(button)


class ResetDefaultTextEditorAction(flow.Action):
    _editor = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(ResetDefaultTextEditorAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._editor.do_reset_default()


class TextEditorsAction(ExtensionBasedEditAction):
    ICON = 'notepad'

    TRACK_PROCESS = False
    EDITOR_NAME = 'Text Editor'

    _DEFAULT_EDITORS = [DefaultEditor]
    _EDITORS = []

    _PREFERENCE_DEFAULT = None

    reset_default_editor = flow.Child(ResetDefaultTextEditorAction)

    set_default = flow.Param().ui(editor='bool')

    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()

    def do_reset_default(self):
        self._PREFERENCE_DEFAULT = None

    def get_buttons(self):
        if self._PREFERENCE_DEFAULT is not None:
            return []
        return super(TextEditorsAction, self).get_buttons()

    def run(self, button):
        if self.set_default.get():
            self._PREFERENCE_DEFAULT = button
            self.set_default.set(False)
        if button is None:
            button = self._PREFERENCE_DEFAULT

        return super(TextEditorsAction, self).run(button)


@TextEditorsAction.add_editor
class TextPadEditor(AbstractEditor):
    LABEL = 'TextPad'

    def get_executable(self):
        return r"I:\bin\TextPad\TextPad.exe"


@TextEditorsAction.add_editor
class SublimeTextEditor(AbstractEditor):
    LABEL = 'SublimeText'

    def get_executable(self):
        return r'I:\bin\SublimeText\current\sublime_text.exe'


class ExploreEditAction(EditAction):
    ICON = 'explorer'

    TRACK_PROCESS = False
    EDITOR_NAME = 'Explorer'

    _file = flow.Parent()

    def _get_raw_path(self):
        return self._file.filename.get()

    def _get_longest_existing_dir_path(self, path):
        path = path.replace('/', '\\')
        while path and (not os.path.exists(path) or '=' in path):
            path = os.path.dirname(path)
        if path and not os.path.isdir(path):
            path = os.path.dirname(path)
        return path

    def _get_edited_path(self, button):
        path = self._get_raw_path().replace('/', '\\')
        path = self._get_longest_existing_dir_path(path)
        return path

    def get_buttons(self):
        return []

    def needs_dialog(self):
        return False

    def _get_executable(self, button):
        return 'explorer.exe'

# class TextEditAction(EditAction):
#
#    ICON = 'notepad'
#
#    TRACK_PROCESS = False
#    EDITOR_NAME = 'Text Editor'
#
#    EDITORS = dict(
#        Gedit=r"I:\bin\gedit\bin\gedit.exe",
#        SublimeText=r'I:\bin\SublimeText\current\sublime_text.exe',
#        TextPad=r"I:\bin\TextPad\TextPad.exe",
#    )
#
#    _file = flow.Parent()
#
#    def __init__(self, parent, name):
#        super(TextEditAction, self).__init__(parent, name)
#        self._edit_buttons = ['TextPad', 'SublimeText', 'Gedit'] # to enforce order
#        self._cancel_buttons = ['Ok :/']
#        return self._edit_buttons
#
#    def _get_edited_path(self, button):
#        path = self._file.filename.get()
#        return path.replace('/', '\\')
#
#    def _get_executable(self, button):
#        return self.EDITORS.get(button) or self.EDITORS['SublimeText']
#
#    def get_buttons(self):
#        path = self._get_edited_path(None)
#        if path is None:
#            self.message.set('Sorry, no filename defined.')
#            return self._cancel_buttons
#        else:
#            self.message.set('Choose an editor for %s' % (os.path.basename(self._get_edited_path(None))))
#            return self._edit_buttons
#
#    def run(self, button):
#        if button in self._cancel_buttons:
#            return
#        super(TextEditAction, self).run(button)

