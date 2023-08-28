import os

from kabaret import flow

from .local_job import LocalJob, LocalJobLogEditAction
from ..action.blender import BlenderEdit


class BlenderJob(LocalJob):

    BACKGROUND = True

    _parent = flow.Parent(3)
    _task = flow.Parent(2)

    def get_environment_namespace(self):
        try:
            return "Blender", self._task.get_environment_namespace()
        except AttributeError:
            return "Blender"

    def get_environment_dict(self):
        from .worker import worker

        env = self.root().project().get_environment(self.get_environment_namespace())

        if isinstance(env, list):
            env = env[0]

        env_dict = os.environ.copy()
        if env:
            env_dict = env.get_env(self, base_environment=env_dict)

        python_path = [
            os.path.dirname(worker.__file__)
        ]

        env_dict["PYTHONPATH"] = ';'.join(python_path)
        return env_dict

    def get_blender_exe(self):
        env = self.root().project().get_environment(self.get_environment_namespace())

        if isinstance(env, list):
            env = env[0]

        try:
            return env.get_editor()
        except Exception:
            import traceback
            traceback.print_exc()
        return BlenderEdit.get_default_executable('')

    def get_blender(self):
        executable = self.get_blender_exe()

        blender_dir = os.path.join(os.path.dirname(executable))
        for element in os.listdir(blender_dir):
            if element.startswith("2.") or element.startswith("3."):
                blender_dir = os.path.join(blender_dir, element)
                break
        return executable, blender_dir

    def initialize_blender_template(self):
        """
        Initialize blender template by copying the template folder into blender folder,
        if there is no blender template, do nothing
        :return: the name of the template
        """
        return ""

    def submit(self):
        from smks_studio.flow.common.jobs.worker import blender_worker
        template = self.initialize_blender_template()

        command_args = [self.get_blender_exe()]

        if self.BACKGROUND:
            command_args.append("-b")
        else:
            self.show_console.set(False)

        command_args.append("--debug-python")
        if template:
            command_args += ["--app-template", template]
        command_args = command_args + ["--python-use-system-env", "--python",
                                       blender_worker.__file__.replace(".pyc", ".py"), "--",  self.oid()]
        return self._create_process(command_args)


class BlenderBABJob(BlenderJob):

    def initialize_blender_template(self):
        import smks_studio.flow.common.dcc_scripts.blender.bab as bab_template
        import shutil

        blender_exe, blender_dir = self.get_blender()

        template_directory = os.path.join(blender_dir, "scripts", "blender_scripts",
                                          "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)
        return "SMKS_BAB"
