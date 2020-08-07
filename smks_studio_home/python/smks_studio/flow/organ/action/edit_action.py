# lib imports

import os
import logging
import subprocess

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction


class EditAction(SmksAction):
    TRACK_PROCESS = True
    EDITOR_NAME = 'Editor'

    CANCEL, OK, FORCE = 'Cancel', 'Ok', 'Open Anyway'

    def __init__(self, parent, name):
        super(EditAction, self).__init__(parent, name)
        self.popen = None
        self._ask_wait = False

    def action_brief(self):
        return "Edit %s with %s" % (self._get_edited_path(''), self.EDITOR_NAME)

    def allow_context(self, context):
        '''
        Subclasses may return None here to cancel the command.
        '''
        if not super(EditAction, self).allow_context(context):
            return False
        filename = self._get_edited_path('')
        if not filename:
            return True
        if not os.path.exists(filename):
            return False
        return True

    @classmethod
    def get_default_executable(cls, button):
        raise NotImplementedError()

    def _get_edited_object(self):
        raise NotImplementedError('%s: %s' % (self.__class__.__mro__, self.oid()))

    def _get_edited_path(self, button):
        try:
            if self._get_edited_object():
                return self._get_edited_object().filename.get()  # expecting that edited object is a File object
        except AttributeError:
            raise NotImplementedError('%s: %s' % (self.__class__.__mro__, self.oid()))
        return ''

    def _get_context_node(self, button):
        return None

    def get_env_namespace(self):
        namespace = self.EDITOR_NAME
        to_edit = self._get_edited_object()
        if to_edit:
            try:
                namespace = (self.EDITOR_NAME, to_edit.get_environment_namespace())
            except AttributeError:
                pass
        return namespace

    def get_environment(self):
        namespace = self.get_env_namespace()
        return self.root().project().get_environment(namespace)

    def get_environment_dict(self, button, for_rendering=False):
        env = self.get_environment()
        base_environment = {}
        if not for_rendering:
            base_environment = os.environ.copy()
        if env:
            env_dict = env.get_env(self._get_context_node(button),
                               for_rendering=for_rendering,
                               base_environment=base_environment)
        else:
            env_dict = os.environ.copy()
        settings = self.get_settings_dict()
        if settings.get("ocio_config_file"):
            env_dict["OCIO"] = settings["ocio_config_file"].replace('\\', '/')
        return dict([(str(key), str(value)) for key, value in env_dict.items()])

    def get_settings_dict(self):
        parent = self._mng.parent
        while parent:
            try:
                return parent.get_settings().as_dict()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        logging.getLogger('kabaret.organ.maya').debug(
            "There is no settings defined. Default settings will be used...")
        try:
            return self.root().project().get_default_settings().as_dict()
        except AttributeError:
            logging.getLogger('kabaret.organ.maya').debug(
                "There is no default settings defined in project...")
            return dict()

    def _get_executable(self, button):
        env = self.get_environment()
        if env:
            try:
                return env.get_editor()
            except Exception:
                pass
        try:
            return self.get_default_executable(button)
        except NotImplementedError:
            raise RuntimeError("Cannot find this application. No environment has been set for %r. "
                               "Please refer to your lead." % self.EDITOR_NAME)

    def _get_command_args(self, button):
        '''
        Subclasses may return None here to cancel the command.
        '''
        filename = self._get_edited_path(button)
        executable = self._get_executable(button)

        if not filename:
            return [executable]
        filename = os.path.normpath(filename)
        if not os.path.exists(filename):
            raise RuntimeError("The file/folder %r does not exists ! Please initialize it first."
                               % filename)
        return [executable, filename]

    def is_running(self):
        if self.popen is None:
            return False

        if self.popen.poll() is not None:
            return False

        return True

    def get_buttons(self):
        if self.is_running():
            self.message.set('%s is already open.' % ' '.join(self.EDITOR_NAME.split(' ')).title())
            return ['Open another one...']
        if self._ask_wait:
            return [self.CANCEL, self.FORCE]
        return []

    def needs_dialog(self):
        self._ask_wait = False
        if self.is_running():
            return True
        try:
            if self._get_edited_object().pull_jobs.locked():
                self.message.set("<font color='#BBB'><b>Please wait while pulling assets...</b></font>")
                self._ask_wait = True
                return True
        except (AttributeError, NotImplementedError) as e:
            logging.getLogger('kabaret.organ').warning(str(e))
        return False

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.is_running():
            if button != 'Open another one...':
                self.message.set(self.message.get() + '!!')
                return
        if self._ask_wait and button != self.FORCE:
            return

        self.message.set('Running the %s.' % ' '.join(self.EDITOR_NAME.split(' ')).title())

        try:
            updating = self._get_edited_object().run_update_local_dependencies()
            if updating:
                logging.getLogger('kabaret.organ').info("Kabaret is updating dependencies")
            else:
                logging.getLogger('kabaret.organ').debug("No dependencies to update")
        except (AttributeError, NotImplementedError) as e:
            logging.getLogger('kabaret.organ').debug(str(e))

        command_args = self._get_command_args(button)
        if command_args is None:
            return
        env = self.get_environment_dict(button)

        logging.getLogger('kabaret.smks_studio.organ').debug('\n'.join((
            '',
            '-------------------',
            ' '.join(command_args),
            '-------------------',
        )))
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags = subprocess.CREATE_NEW_PROCESS_GROUP
        except (AttributeError, NameError):
            popen = subprocess.Popen(command_args, env=env)  # Not windows
        else:
            try:
                popen = subprocess.Popen(command_args, env=env, startupinfo=si)
            except OSError as e:
                popen = subprocess.Popen(command_args, env=env)

        if self.TRACK_PROCESS:
            self.popen = popen



class AbstractEditor(object):
    LABEL = '!!!Abstract Editor!!!'
    EDITOR_NAME = 'Editor'

    @classmethod
    def accepts_extension(cls, extension):
        return True

    def __init__(self, project, filename, action):
        super(AbstractEditor, self).__init__()
        self._filename = filename
        self._action = action
        self._project = project

    def get_default_executable(self):
        raise NotImplementedError()

    def get_executable(self):
        env = self._project.get_environment(self.EDITOR_NAME)
        if env:
            return self._project.get_environment(self.EDITOR_NAME).get_editor()
        return self.get_default_executable()

    def _get_context_node(self, edited_object):
        return None

    def get_command_args(self):
        return [self.get_executable(), self._filename]

    def get_environment_dict(self, for_rendering=False):
        edited_object = self._action._get_edited_object()
        env = edited_object.root().project().get_environment(self.EDITOR_NAME)
        base_environment = {}
        if not for_rendering:
            base_environment = os.environ.copy()
        if env:
            return env.get_env(self._get_context_node(edited_object),
                               for_rendering=for_rendering,
                               base_environment=base_environment)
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

    @classmethod
    def get_default_executable(cls, button):
        return cls._EDITORS[0].get_default_executable(button)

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

    def get_editor(self, button):
        editor_type = self._get_editor_type(button)
        return editor_type and editor_type(self.root().project(), self._get_edited_path(button), self) or None

    def _get_command_args(self, button):
        editor = self.get_editor(button)
        return editor.get_command_args()

    def get_environment_dict(self, button, for_rendering=False):
        editor = self.get_editor(button)
        return editor.get_environment_dict(for_rendering)

    def _get_executable(self, button):
        editor = self.get_editor(button)
        return editor._get_executable(button)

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
    EDITOR_NAME = 'TextEditor'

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

    @classmethod
    def get_default_executable(cls, button):
        return r"I:\bin\TextPad\TextPad.exe"

    def get_executable(self):
        return r"I:\bin\TextPad\TextPad.exe"


@TextEditorsAction.add_editor
class SublimeTextEditor(AbstractEditor):
    LABEL = 'SublimeText'

    @classmethod
    def get_default_executable(cls, button):
        return r'I:\bin\SublimeText\current\sublime_text.exe'

    def get_executable(self):
        return r'I:\bin\SublimeText\current\sublime_text.exe'


class ExploreEditAction(EditAction):
    ICON = 'open_folder'

    TRACK_PROCESS = False
    EDITOR_NAME = 'Explorer'

    _file = flow.Parent()
    
    def __init__(self, parent, name):
        super(ExploreEditAction, self).__init__(parent, name)

    @classmethod
    def get_default_executable(cls, button):
        return 'explorer.exe'

    def action_brief(self):
        return "Open %s in system file browser" % self._get_edited_path('')

    def _get_edited_object(self):
        return self._file

    def _get_raw_path(self):
        return self._file.filename.get()

    def _get_longest_existing_dir_path(self, path):
        path = path.replace('/', '\\')
        while path and (not os.path.exists(path) or '=' in path):
            path = os.path.dirname(path)
            if path == os.path.dirname(path):
                return ''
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

