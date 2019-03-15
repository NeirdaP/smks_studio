import os
import logging

from kabaret import flow


class CreateEnvAction(flow.Action):

    _environments = flow.Parent()
    environment_name = flow.Param("")

    CANCEL, OK = 'Damn what am i doing here ? Sorry I made a mistake...', 'Let\'s do this bro'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to create an environment for %s" % self._environments.name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.environment_name.get() in self._environments.mapped_names():
            self.message.set("<font color='orange'>The environment %r already exists !</font>"
                             % self.environment_name.get())
            return self.get_result(close=False)
        self._environments.add(self.environment_name.get())
        self._environments.touch()


class Environments(flow.Map):

    create_environment = flow.Child(CreateEnvAction)

    def __init__(self, parent, name):
        super(Environments, self).__init__(parent, name)
        self._default = None

    @classmethod
    def mapped_type(cls):
        return Environment

    def get_default(self):
        if not self._default:
            items = self.mapped_items()
            if not items:
                raise RuntimeError("There is no environment set for this editor !")
            self._default = items[0]
            for item in self.mapped_items():
                if item.is_default.get():
                    self._default = item
        return self._default

    def set_default(self, env_name):
        default = self.get_default()
        default.is_default.set(False)
        if env_name:
            self._default = self.get_mapped(env_name)
            self._default.is_default.set(True)


class EditorEnvironments(flow.Object):

    environments = flow.Child(Environments)

    def __init__(self, parent, name):
        super(EditorEnvironments, self).__init__(parent, name)
        self._default = None

    def get_default(self):
        return self.environments.get_default()

    def set_default(self, env_name):
        self.environments.set_default(env_name)

    def environment_type(self):
        return self.environments.mapped_type()

    def add(self, environment_name, environment_type=None):
        if not environment_type:
            environment_type = self.environment_type()
        self.environments.add(environment_name, environment_type)


class MakeDefaultAction(flow.Action):

    _editor_environments = flow.Parent(2)
    _env = flow.Parent()

    CANCEL, OK = 'Hmmm sounds a bad idea finally', 'Yes do it !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Set this environment (%s) as default for %s ?' %
                         (self._env.name(), self._editor_environments.name()))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._editor_environments.set_default(self._env.name)


class Environment(flow.Object):

    make_default = flow.Child(MakeDefaultAction).ui(hidden=True)
    is_default = flow.Param(False).ui(editor='bool', editable=False)
    install_path = flow.Computed()

    _INSTALL_PATHS = []

    def __init__(self, parent, name):
        super(Environment, self).__init__(parent, name)
        self._set_up = False
        self._context_oid = ''
        self._env = {}

    def compute_child_value(self, child_value):
        if child_value is self.install_path:
            self.install_path.set(self.find_install_path())
        else:
            super(Environment, self).compute_child_value(child_value)

    def get_editor(self):
        raise NotImplementedError()

    def find_install_path(self):
        logger = logging.getLogger('kabaret.smks_studio')
        logger.debug('Looking for installation path')
        install_path = None
        for path in self._INSTALL_PATHS:
            logger.debug('   ' + path)
            if os.path.isdir(path):
                logger.debug('    Found!')
                install_path = path
                break
            logger.debug('    Missing.')
        if install_path is None:
            raise Exception('Could not find installation path')
        return install_path

    def find_exe(self):
        return os.path.join(self.find_install_path(), 'bin', self.executable_name())

    def executable_name(self):
        raise NotImplementedError()

    def get_env(self, environment):
        if not self._set_up:
            self._env = environment
            self.setup()
            self._set_up = True
        return self._env

    def set_context_oid(self, oid):
        self._context_oid = oid
        self._set_up = False

    def setup_context_oid(self):
        if self._context_oid:
            self._env['KABARET_CONTEXT_OID'] = str(self._context_oid)
        self._env['KABARET_ENVIRONMENT_OID'] = str(self.oid())

    def setup_editor_variable(self):
        self.setup_context_oid()

    def get_smks_studio_home(self):
        import smks_studio

        return os.path.normpath(
            os.path.join(smks_studio.__file__, '..', '..')
        )

    def setup_smks_studio_home(self):
        self._env['SMKS_STUDIO_HOME'] = self.get_smks_studio_home()

    def log_env(self):
        logger = logging.getLogger('kabaret.smks_studio.maya')
        logger.debug('---------- %s ENV' % self.__class__.__name__)
        for k, v in sorted(self._env.items()):
            logger.debug('%30s %r' % (k, v))
        logger.debug('---------- %s PYTHONPATH' % self.__class__.__name__)
        for p in self._env['PYTHONPATH'].split(';'):
            logger.debug('\t' + p)

    def setup(self):
        logging.getLogger('kabaret.smks_studio').info('Setting Up %s Environment...' % self.__class__.__name__)

        self.setup_context_oid()
        self.setup_smks_studio_home()
        self.setup_editor_variable()
