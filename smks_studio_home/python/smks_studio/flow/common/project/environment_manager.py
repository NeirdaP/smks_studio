# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_kabaret.flow import SmksObject

from smks_studio.flow.common.action.environment import EditorEnvironments, CustomEnvironments
from smks_studio.flow.common.action.environment.maya_env import MayaEnvironments
from smks_studio.flow.common.action.environment.blender_env import BlenderEnvironments
from smks_studio.flow.common.action.environment.nuke_env import NukeEnvironments, MariEnvironments
from smks_studio.flow.common.action.environment.after_effects_env import AfterEffectsEnvironments, PhotoshopEnvironments
from smks_studio.flow.common.action.environment.vrak_env import VrakEnvironments
from smks_studio.flow.common.action.environment.substance_env import SubstanceEnvironments
from smks_studio.flow.common.action.environment.houdini_env import HoudiniEnvironments

class ZBrushEnvironment(CustomEnvironments):
    EXECUTABLE_FOLDER = 'pixologic/ZBrush'
    EXECUTABLE = 'ZBrush'
    DEFAULT_VERSION = '2019'


class EnvironmentsMap(flow.DynamicMap):

    _custom_names = flow.OrderedStringSetParam()

    PREDEFINED = {
        'Blender': BlenderEnvironments,
        'Maya': MayaEnvironments,
        'Nuke': NukeEnvironments,
        'AfterEffects': AfterEffectsEnvironments,
        'Photoshop': PhotoshopEnvironments,
        'Substance': SubstanceEnvironments,
        'Houdini': HoudiniEnvironments,
        'Vrak': VrakEnvironments,
    }

    def __init__(self, parent, name):
        super(EnvironmentsMap, self).__init__(parent, name)
        for env in self.mapped_items():
            if not env.environments.mapped_names():
                env.add_default_environment()

    @classmethod
    def mapped_type(cls):
        return EditorEnvironments

    def get_maya_project_path(self):
        return self.root().project().get_maya_project_path().replace('\\', '/')

    def add_custom(self, name):
        if '.' in name:
            raise TypeError(
                'Invalid object name %r (it must be a valid attribute name).' % (name,))
        try:
            exec(name + '=None') in {}
        except:
            raise TypeError(
                'Invalid object name %r (it must be a valid attribute name).' % (name,))
        if name in self.mapped_names():
            raise ValueError(
                'An item %r is already mapped in %r.' %
                (
                    name, self._mng.oid()
                )
            )
        self._custom_names.add(name, 0)
        env = self.get_mapped(name)
        env.add_default_environment()
        return env

    def remove_custom(self, name):
        self._custom_names.remove(name)

        try:
            self._mng.destroy_child(name)
        except flow.MissingChildError:
            pass

    def mapped_names(self, page_num=0, page_size=None):
        names = self._custom_names.get()
        for name in self.PREDEFINED:
            if name not in names:
                names.append(name)
        return names

    def _get_mapped_item_type(self, mapped_name):
        env = self.PREDEFINED.get(mapped_name)
        if env:
            return env
        if mapped_name in self._custom_names.get():
            return CustomEnvironments
        return super(EnvironmentsMap, self)._get_mapped_item_type(mapped_name)

    def get_user_away_path(self):
        return self.root().project().get_user_away_path().replace('\\', '/')

    def get_environment(self, environment_name):
        try:
            env, sub_env = environment_name
        except (ValueError, TypeError):
            env, sub_env = environment_name, ''

        try:
            sub_env.split(';')[1]
        except (IndexError, AttributeError):  # original behavior
            pass
        else:
            return [  # custom behavior if ';'
                self.get_mapped(env).get(sub_namespace)
                for sub_namespace in sub_env.split(';')
            ]

        try:
            if sub_env:
                return self.get_mapped(env).get(sub_env)
            else:
                return self.get_mapped(env).get_default()
        except (flow.MappedNameError, flow.MissingChildError) as e:
            return None


class AddCustomEnvironment(flow.Action):

    _environments = flow.Parent()

    environment_name = flow.Param('')
    executable_folder = flow.Param('')
    version = flow.Param('')
    executable = flow.Param('')

    CANCEL, OK = "Cancel", "Ok"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("<font color='#F05656'>Please set an environment name !</font>")
            return self.get_result(close=False)
        if not self.executable_folder.get():
            self.message.set("<font color='#F05656'>Please set the executable folder !</font>")
            return self.get_result(close=False)
        if not self.executable.get():
            self.message.set("<font color='#F05656'>Please set the executable name !</font>")
            return self.get_result(close=False)
        custom_env = self._environments.environments.add_custom(self.environment_name.get())
        custom_env.executable_folder.set(self.executable_folder.get())
        custom_env.version.set(self.version.get())
        custom_env.executable.set(self.executable.get())
        return self.get_result(goto=custom_env.oid())


class RemoveCustomEnvironment(flow.Action):

    _environments = flow.Parent()

    environment_name = flow.Param('')
    password = flow.Param("").ui(editor="password")

    CANCEL, OK = "Cancel", "Ok"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Remove environment:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.environment_name.get():
            self.message.set("<font color='#F05656'>Please set an environment name !</font>")
            return self.get_result(close=False)
        if self.password.get() != "FUCKIT":
            self.message.set("Nice try but <font color='#F05656'>This is not the right password !</font>")
            return self.get_result(close=False)
        self._environments.environments.remove_custom(self.environment_name.get())
        self._environments.touch()
        self._environments.environments.touch()


class EnvironmentManager(SmksObject):

    ICON = 'settings'

    add_custom_environment = flow.Child(AddCustomEnvironment)
    remove_custom_environment = flow.Child(RemoveCustomEnvironment).ui(hidden=True)
    environments = flow.Child(EnvironmentsMap).ui(expanded=True)

    def get_environment(self, environment_name):
        return self.environments.get_environment(environment_name)

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)
