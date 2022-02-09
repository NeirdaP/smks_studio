import os
from kabaret import flow
from smks_studio.flow.common.action.environment import EditorEnvironments
from smks_studio.flow.common.action.environment import Environment


class HoudiniEnvironment(Environment):
    """
    Houdini Environment
    """
    _environments = flow.Parent(2)

    DEFAULT_VERSION = "17.5.460"
    DEFAULT_INSTALL_PATH = r"C:\software\SideEffectsSoftware\houdini\17.5.460"

    version = flow.Param("", value_type=Environment.version.related_type).watched()
    houdini_project_path = flow.Computed()
    user_away_path = flow.Computed()

    def __init__(self, parent, name):
        super(HoudiniEnvironment, self).__init__(parent, name)

    def compute_child_value(self, child_value):
        if child_value is self.houdini_project_path:
            project = self.root().project()
            self.houdini_project_path.set(os.path.join(project.get_away_path(), 'HoudiniProjects').replace('\\', '/'))
        elif child_value is self.user_away_path:
            project = self.root().project()
            self.user_away_path.set(project.get_user_away_path().replace('\\', '/'))
        else:
            super(HoudiniEnvironment, self).compute_child_value(child_value)

    def install_folder_name(self):
        return "SideEffectsSoftware/houdini"

    def executable_name(self):
        return 'houdinifx.exe'

    def get_hython(self):
        return os.path.abspath(os.path.join(self.install_path.get(), "bin", "hython2.7.exe"))


class HoudiniEnvironments(EditorEnvironments):

    NAMESPACE = "Houdini"

    def __init__(self, parent, name):
        super(HoudiniEnvironments, self).__init__(parent, name)
        qualified_type_name = self._mng.get_qualified_type_name(HoudiniEnvironment)
        for name in self.environments.mapped_names():
            self.environments._mapped_types.set_key(name, qualified_type_name)

    def environment_type(self):
        return HoudiniEnvironment

    def add_default_environment(self):
        env = self.add("Default")
        self.touch()