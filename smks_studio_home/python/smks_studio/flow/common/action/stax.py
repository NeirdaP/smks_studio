import os

from kabaret import flow

from .edit_action import EditAction



class StaxEdit(EditAction):

    ICON = 'stax'

    EDITOR_NAME = 'Stax'
    # ACCEPT_PULL = True

    # _scene = flow.Parent()
    _entity = flow.Parent()

    # def initialize_blender_template(self, button):
    #     """
    #     Initialize blender template by copying the template folder into blender folder,
    #     if there is no blender template, do nothing
    #     :return: the name of the template
    #     """
    #     return ""

    def get_env_namespace(self):
        # Use the default blender env for Stax:
        namespace = ('Blender', 'Default')
        return namespace

    def allow_context(self, context):
        # overridden to allow the action even though self._get_edited_path() returns nothing
        return True

    def _get_edited_object(self):
        return self._entity

    def get_blender(self, button):
        executable = self._get_executable(button)

        blender_dir = os.path.join(os.path.dirname(executable))
        for element in os.listdir(blender_dir):
            if element.startswith("2."):
                blender_dir = os.path.join(blender_dir, element)
                break
        return executable, blender_dir

    def _get_blender_arguments(self, button):
        return []

    def is_batch_mode(self, button):
        return False

    def get_environment_dict(self, button, for_rendering=False):
        from smks_studio.flow.common.dcc_scripts.blender import blender_scripts

        import sys
        import socket  # socket is imported from native Lib

        env = super(StaxEdit, self).get_environment_dict(button, for_rendering)
        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__))).lower() # Hahaa ^o^

        PYTHONPATH = [
            os.path.abspath(path) for path in sys.path
            if python_dir not in os.path.realpath(path).lower()
        ]
        env["PYTHONPATH"] = ';'.join(PYTHONPATH)

        if not self.is_batch_mode(button):
            env["BLENDER_USER_SCRIPTS"] = os.path.dirname(blender_scripts.__file__)

        return env

    def _get_context_node(self, button):
        return None
        # try:
        #     object = self._get_edited_object()
        #     return object.get_context_node()
        # except:
        #     return None

    def _get_command_args(self, button):
        from smks_studio.flow.common.dcc_scripts.blender.process import run_worker

        executable, blender_dir = self.get_blender(button)
        # template = self.initialize_blender_template(button)

        args = [executable]

        # if template:
        args += ["--app-template", 'stax']

        # if self.is_batch_mode(button):
        #     args += ['-b', "--debug-python", "--python", run_worker.__file__.replace(".pyc", ".py")]

        # edited_path = self._get_edited_path(button)
        # if edited_path:
        #     args.append(edited_path)

        # additional_args = self._get_blender_arguments(button)
        # if additional_args:
        #     additional_args = ["--"] + additional_args

        return args #+ additional_args



