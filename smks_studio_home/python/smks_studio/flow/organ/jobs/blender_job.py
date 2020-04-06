import os

from kabaret import flow

from .local_job import LocalJob, LocalJobLogEditAction
from ..action.blender import BlenderEdit


class BlenderJob(LocalJob):

    _parent = flow.Parent(3)

    def get_environment_namespace(self):
        return "Blender"

    def submit(self):
        from .worker import blender_worker

        command_args = [BlenderEdit.get_default_executable(''), '-b', "--debug-python"]
        command_args = command_args + ["--python", blender_worker.__file__.replace(".pyc", ".py"), "--",  self.oid()]

        return self._create_process(command_args)
