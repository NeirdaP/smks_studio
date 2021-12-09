# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import

import os

import kabaret.flow as flow

from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeAction
# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.common_resources_file import InitializeCommonResourceAction
from smks_studio.flow.common.action.blender import BlenderEdit, BABBlenderEdit
from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.file.file import File


class BlenderListDependenciesJob(BlenderJob):

    _scene = flow.Parent()
    _dependencies = flow.Param([])

    def get_blender_exe(self):
        return self._scene.blender_edit._get_executable('')

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.blender.utils import list_dependencies_path
        self._dependencies.set(list_dependencies_path())

    def dependencies(self):
        return self._dependencies.get()


class BlenderReplacePathJob(BlenderJob):

    _scene = flow.Parent()
    _replacements = flow.Param()

    def get_blender_exe(self):
        return self._scene.blender_edit._get_executable('')

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.blender.utils import replace_path_everywhere

        for paths in self._replacements.get():
            for old_path, new_path in paths:
                if os.path.exists(new_path):
                    replace_path_everywhere(old_path, new_path)

    def set_replacements(self, replacements):
        return self._replacements.set(replacements)


class BlenderScene(File):
    ICON = 'blender'

    blender_edit = flow.Child(BlenderEdit).ui(label='Open in Blender')
    _list_dependencies_job = flow.Child(BlenderListDependenciesJob)
    _replace_path_job = flow.Child(BlenderReplacePathJob)

    def path_extension(self):
        return 'blend'

    def get_edit_action(self):
        return self.blender_edit

    def get_context_node(self):
        from smks_kabaret.utils import find_attr_in_parents
        get_context_node = find_attr_in_parents(self, "get_context_node")
        if get_context_node:
            return get_context_node()
        return None

    def list_dependencies(self):
        self._list_dependencies_job.submit()
        self._list_dependencies_job.wait()

        dependencies = dict()
        for path in self._list_dependencies_job.dependencies():
            dependencies[path] = [0]

        return dependencies

    def replace_paths_in_file(self, replacements, progress_visitor=None):
        """
        :param replacements: dict of (file position, iterable replacements (old, new))
        """
        _replacements = []
        for replacement in replacements.values():
            _replacements.append(list(replacement))
        self._replace_path_job.set_replacements(_replacements)
        self._replace_path_job.submit()
        self._replace_path_job.wait()


class BlenderCommonResource(BlenderScene):
    """
    Common resources for Blender type files
    """
    ICON = 'blender'

    init_resource = flow.Child(InitializeCommonResourceAction).ui(label='Initialize from base')


class BlenderBAB(BlenderScene):

    blender_edit = flow.Child(BABBlenderEdit).ui(label='Open in Blender').ui(hidden=True)

