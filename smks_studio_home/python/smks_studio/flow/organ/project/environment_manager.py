from kabaret import flow

from environment import EditorEnvironments
from environment.maya_env import MayaEnvironments
from environment.nuke_env import NukeEnvironments


class EnvironmentsMap(flow.DynamicMap):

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

    def mapped_names(self, page_num=0, page_size=None):
        return [
            'Maya',
            'Nuke',
        ]

    def _get_mapped_item_type(self, mapped_name):
        if mapped_name == 'Maya':
            return MayaEnvironments
        if mapped_name == 'Nuke':
            return NukeEnvironments
        return super(EnvironmentsMap, self)._get_mapped_item_type(mapped_name)

    def get_user_away_path(self):
        return self.root().project().get_user_away_path().replace('\\', '/')

    def get_environment(self, environment_name):
        try:
            env, sub_env = environment_name
        except (ValueError, TypeError):
            env, sub_env = environment_name, ''
        if sub_env:
            return self.get_mapped(env.title()).get(sub_env)
        else:
            return self.get_mapped(env.title()).get_default()


class EnvironmentManager(flow.Object):

    environments = flow.Child(EnvironmentsMap)

    def get_environment(self, environment_name):
        return self.environments.get_environment(environment_name)
