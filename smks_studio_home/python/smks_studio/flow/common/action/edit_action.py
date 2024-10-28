# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports
import getpass
import os
import logging
import subprocess
import threading
import time

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction


class EditAction(SmksAction):
    TRACK_PROCESS = True
    ACCEPT_PULL = False
    EDITOR_NAME = 'Editor'

    CANCEL, OK, FORCE_REMOTE, FORCE, FORCE_LOCAL, FORCE_PULL, INITIALIZE =\
        'Cancel', 'Open', 'Open Server', 'Open Anyway', 'Open Local', 'Pull N Edit', 'Initialize'

    def __init__(self, parent, name):
        super(EditAction, self).__init__(parent, name)
        self.popen = None
        self._ask_wait = False
        self.cancel_button = self.make_button(
            run_oid='',
            button_text="Cancel",
        )
        self.ok_button = self.make_button(
            run_oid=self.oid() + '/run',
            button_text="Open",
            button_background="#9a9",
            button_foreground="#373",
        )
        self.force_button = self.make_button(
            run_oid=self.oid() + '/run',
            button_text="Open Anyway",
        )
        self.remote_button = self.make_button(
            run_oid=self.oid() + '/run',
            button_text="Open Remote",
            button_icon=('icons.flow', 'server')
        )
        self.local_button = self.make_button(
            run_oid=self.oid()+'/run',
            button_text="Open Local",
            button_icon=('icons.flow', 'local')
        )
        self.pull_n_edit_button = self.make_button(
            run_oid=self.oid()+'/run',
            button_text="Pull N Edit",
            button_background="#9b9",
            button_foreground="#161",
            button_icon=('icons.flow', 'pull')
        )
        self.init_button = self.make_button(
            run_oid=self.oid()+'/run',
            button_text="Initialize",
        )

    def action_brief(self):
        return "Edit %s with %s" % (self._get_edited_path(''), self.EDITOR_NAME)

    @classmethod
    def get_default_executable(cls, button):
        raise NotImplementedError()

    @classmethod
    def run_for(cls, path):
        import subprocess
        return subprocess.Popen([cls.get_default_executable(''), path])

    def _get_edited_object(self):
        raise NotImplementedError('%s: %s' % (self.__class__.__mro__, self.oid()))

    def _get_edited_path(self, button):
        edited = self._get_edited_object()
        if edited:
            try:
                return edited.working_path()
            except AttributeError:
                try:
                    return edited.path()
                except (AttributeError, TypeError):
                    return edited.path()  # expecting that edited object is a PathMixin object
        return ''

    def _get_context_node(self, button):
        """
        :param button:
        :rtype: flow.Object
        """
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
        """
        :rtype: smks_studio.flow.common.action.environment.Environment|
        list[smks_studio.flow.common.action.environment.Environment]
        """
        namespace = self.get_env_namespace()
        try:
            namespace[1].split(';')[1]
        except (IndexError, AttributeError):  # original behavior
            return self.root().project().get_environment(namespace)
        return [  # custom behavior if ';'
            self.root().project().get_environment((namespace[0], sub_namespace))
            for sub_namespace in namespace[1].split(';')
        ]

    def get_environment_dict(self, button, for_rendering=False):
        environments = self.get_environment()
        if not isinstance(environments, list):
            environments = [environments]

        env_dict = {}
        if not for_rendering:
            env_dict = os.environ.copy()

        for env in environments:
            if env:
                env_dict = env.get_env(
                    self._get_context_node(button),
                    for_rendering=for_rendering,
                    base_environment=env_dict
                )
            else:
                env_dict = os.environ.copy()
                context = self._get_context_node(button)
                if context:
                    env_dict['KABARET_CONTEXT_OID'] = context.oid()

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
        logging.getLogger('kabaret.smks_studio.maya').debug(
            "There is no settings defined. Default settings will be used...")
        try:
            return self.root().project().get_default_settings().as_dict()
        except (AttributeError, NotImplementedError):
            logging.getLogger('kabaret.studio.maya').debug(
                "There is no default settings defined in project...")
            return dict()

    # should be public
    def _get_executable(self, button):
        environments = self.get_environment()
        if not isinstance(environments, list):
            environments = [environments]

        for env in environments:
            if env:
                return env.get_editor()
            try:
                return self.get_default_executable(button)
            except NotImplementedError:
                logging.getLogger('kabaret.studio.maya').warning(
                    "Cannot find this application."
                    " No environment has been set for %r."
                    "Please refer to your lead." % self.EDITOR_NAME
                )
        return None

    def _get_command_args(self, button):
        '''
        Subclasses may return None here to cancel the command.
        '''
        filename = self._get_edited_path(button)
        executable = self._get_executable(button)
        if not executable:
            raise RuntimeError("Cannot find executable for %s" % self.name())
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
        from ..file.file import File

        if self.is_running():
            self.message.set('%s is already open.' % ' '.join(self.EDITOR_NAME.split(' ')).title())
            return [self.force_button]

        # Push Pull Mode
        if self.root().project().push_pull_mode.get():
            try:
                file_object = self._get_edited_object()
            except (AttributeError, NotImplementedError) as e:
                pass
            else:
                if isinstance(file_object, File):
                    if file_object.local_file_is_outdated():
                        self.set_warning_message("Your local version is outdated, pull before editing ?")
                        buttons = [self.cancel_button, self.ok_button, self.pull_n_edit_button]
                        if os.path.exists(file_object.local_path()):
                            buttons.append(self.local_button)
                        return buttons

        # Check if initialized
        try:
            file_object = self._get_edited_object()
        except (AttributeError, NotImplementedError) as e:
            pass
        else:
            if file_object.creation_date() == 0:
                self.set_warning_message("This file is not initialized yet.")
                try:
                    self._mng.parent.initialize
                except AttributeError:
                    try:
                        self._mng.parent._mng.parent.initialize
                    except AttributeError:
                        logging.getLogger("kabaret.smks_studio").debug("There is no initialize button for this task")
                        return [self.cancel_button]
                    else:
                        return [self.init_button, self.cancel_button]
                else:
                    return [self.init_button, self.cancel_button]

        if self._ask_wait:
            return [self.cancel_button, self.force_button]
        return [self.OK]

    def needs_dialog(self):
        from ..file.file import File

        self._ask_wait = False
        if self.is_running():
            return True
        if self.root().project().push_pull_mode.get():
            try:
                file_object = self._get_edited_object()
            except (AttributeError, NotImplementedError) as e:
                pass
            else:
                if isinstance(file_object, File):
                    if file_object.local_file_is_outdated():
                        return True
                    if file_object.pull_jobs.locked():
                        self.message.set("<font color='#BBB'><b>Please wait while pulling asset...</b></font>")
                        self._ask_wait = True
                        return True

        try:
            file_object = self._get_edited_object()
        except (AttributeError, NotImplementedError) as e:
            pass
        else:
            if isinstance(file_object, File):  # Can be none if we are in Appz
                if file_object.is_versioned():  # Check if the file is versioned to get the user
                    lock_info = file_object.get_lock_info()[0]
                    if lock_info and lock_info != self.root().session().cmds.Flow.current_user()["account_name"]:
                        # Check if it's not lock by ourself
                        self.set_warning_message("This file is locked by <b>{}</b>, are you"
                                         " sure to open it ?".format(lock_info))
                        return True
                elif not os.path.isfile(file_object.path()):
                    # The file isn't initialize, the init button will be add in the get_button method
                    return True

        return False

    def pull_n_edit(self, file_object, button, force=False):
        """
        :type file_object: smks_studio.flow.common.file.file.File
        :type button: str
        """
        time.sleep(1)
        job = file_object.pull_jobs.create_job()
        logging.getLogger('kabaret.smks_studio.%s' % job.__class__.__name__).info(
            "Downloading file before editing...\nprogress:0"
        )
        job.force.set(force)
        job.notify_end.set(False)
        job.submit()
        job.wait()
        self.execute(button)

    def run(self, button):

        from ..file.file import File

        if button == self.CANCEL:
            return

        if button == self.FORCE:
            return self.execute(button)

        try:
            file_object = self._get_edited_object()
        except (AttributeError, NotImplementedError) as e:
            file_object = None

        if button == self.INITIALIZE:
            try:
                return self.get_result(next_action=self._mng.parent.initialize.oid())
            except(AttributeError, NotImplementedError) as e:
                try:
                    return self.get_result(next_action=self._mng.parent._mng.parent.initialize_action.oid())
                except(AttributeError, NotImplementedError) as e:
                    logging.getLogger("kabaret.smks_studio").info("There is no initialize button for this task")
            return

        if self.ACCEPT_PULL:
            # TODO: check this piece of code when reworking on push/pull, should we force local if
            # local file become more recent
            if isinstance(file_object, File):
                force_pull = button == self.FORCE_PULL and self.root().project().push_pull_mode.get()
                # file_object.force_local.set(button is self.FORCE_LOCAL)
                if force_pull:
                    threading.Thread(target=self.pull_n_edit, args=[file_object, button, force_pull]).start()
                    return
                elif file_object.is_local():
                    threading.Thread(target=self.pull_n_edit, args=[file_object, button, False]).start()
                    return

        return self.execute(button)

    def execute(self, button):
        from smks_studio.flow.common.file.versioning import Versionable

        logger = logging.getLogger('kabaret.smks_studio')

        command_args = self._get_command_args(button)
        if command_args is None:
            return
        env = self.get_environment_dict(button)

        try:
            file_object = self._get_edited_object()
            vs_system = file_object.root().project().versioning_system()
            locker, is_you = vs_system.get_locker(file_object)
            env['KABARET_FILE_LOCK'] = "0"
            if locker:
                env["KABARET_FILE_LOCK"] = "1"
        except Exception as e:
            logger.debug("Error acquiring file object handle: {}".format(e))

        logger.debug(' '.join(command_args))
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

        try:
            file_object = self._get_edited_object()
        except (AttributeError, NotImplementedError) as e:
            pass
        else:
            if isinstance(file_object, Versionable):
                self.root().project().versioning_system().on_edit(file_object, popen)

        if self.TRACK_PROCESS:
            self.popen = popen


class AbstractEditor(object):
    LABEL = '!!!Abstract Editor!!!'
    ICON = 'action'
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
        if isinstance(env, list):
            env = env[0]
        if env:
            return env.get_editor()
        return self.get_default_executable()

    def _get_context_node(self, edited_object):
        return None

    def get_command_args(self):
        return [self.get_executable(), self._filename]

    def get_environment_dict(self, for_rendering=False):
        edited_object = self._action._get_edited_object()
        env = edited_object.root().project().get_environment(self.EDITOR_NAME)

        if isinstance(env, list):
            env = env[0]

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
        return editor_type and editor_type(self.root().project(), self._get_edited_path(button),
                                           self) or None

    def _get_command_args(self, button):
        editor = self.get_editor(button)
        return editor.get_command_args()

    def get_environment_dict(self, button, for_rendering=False):
        editor = self.get_editor(button)
        return editor.get_environment_dict(for_rendering)

    def _get_executable(self, button):
        editor = self.get_editor(button)
        return editor.get_executable()

    def get_buttons(self):
        path = self._get_edited_path(None)
        if path is None:
            self.message.set('Sorry, no filename defined.')
            return self._cancel_buttons
        else:
            self.message.set('Choose an editor for %s' % (os.path.basename(path),))
            return [
                self.make_button(button_text=editor.LABEL, button_icon=editor.ICON)
                for editor in self._get_editor_types(path)
            ]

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


@TextEditorsAction.add_editor
class TextPadEditor(AbstractEditor):
    LABEL = 'TextPad'
    ICON = 'notepad'

    @classmethod
    def get_default_executable(cls):
        return r"R:\third_party\Textpad\TextPad.exe"

    def get_executable(self):
        return self.get_default_executable()


@TextEditorsAction.add_editor
class SublimeTextEditor(AbstractEditor):
    LABEL = 'SublimeText'
    ICON = 'sublime_text'

    @classmethod
    def get_default_executable(cls):
        return r"R:\third_party\SublimeText\current\sublime_text.exe"

    def get_executable(self):
        return self.get_default_executable()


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

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.utils.file import open_file_manager
        open_file_manager(self._get_edited_path(button))

