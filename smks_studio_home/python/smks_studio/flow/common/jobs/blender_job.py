import os
import logging

from kabaret import flow

from .local_job import LocalJob
from smks_studio.flow.common.action.blender import BlenderEdit


class BlenderJob(LocalJob):

    BACKGROUND = True

    _parent = flow.Parent(3)

    def get_environment_namespace(self):
        return "Blender"

    def get_blender_exe(self):
        return BlenderEdit.get_default_executable('')

    def get_blender(self):
        executable = self.get_blender_exe()

        blender_dir = os.path.join(os.path.dirname(executable))
        for element in os.listdir(blender_dir):
            if element.startswith("2."):
                blender_dir = os.path.join(blender_dir, element)
                break
        return executable, blender_dir

    def initialize_blender_template(self):
        return ''

    def submit(self):
        from smks_studio.flow.common.jobs.worker import blender_worker
        template = self.initialize_blender_template()

        command_args = [self.get_blender_exe()]

        if self.BACKGROUND:
            command_args.append("-b")
        else:
            self.show_console.set(False)

        if logging.getLogger('kabaret.smks_studio.blender').level == logging.DEBUG:
            command_args.append("--debug-python")
        if template:
            command_args += ["--app-template", template]
        command_args = command_args + ["--python", blender_worker.__file__.replace(".pyc", ".py"), "--", self.oid()]

        return self._create_process(command_args)


class BlenderBABJob(BlenderJob):

    def initialize_blender_template(self):
        return ""
