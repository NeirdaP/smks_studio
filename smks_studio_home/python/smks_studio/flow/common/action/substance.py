# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import logging

import kabaret.flow as flow
from .edit_action import EditAction


class SubstanceContext(flow.Object):

    def install_context(self, env):
        """
        :param smks_studio.flow.common.action.environment.Environment env: callback called when the context
        has been installed
        """
        logging.getLogger("kabaret.smks_studio.substance").debug("Nothing to install")

    def install_plugin(self, environment, plugin_folder, parameters=None):
        """
        :param smks_studio.flow.common.action.environment.substance_env.SubstanceEnvironment environment:
        :param dict parameters: parameters to send to the plugin.
        :param str plugin_folder: plugin folder path.
        """
        import shutil

        dst_path = os.path.join(environment.get_plugins_path(), os.path.basename(plugin_folder))
        try:
            shutil.copytree(plugin_folder, dst_path, dirs_exist_ok=True)
        except TypeError:  # python < 3.8
            try:
                shutil.rmtree(dst_path, ignore_errors=True)
            except OSError:
                pass
            shutil.copytree(plugin_folder, dst_path)

        if parameters:
            with open(os.path.join(dst_path, "parameters.js"), 'w') as fp:
                for key, value in parameters.items():
                    fp.write("var %s=%r;\n" % (key, value))


class SubstanceEdit(EditAction):
    ICON = 'substance'
    EDITOR_NAME = 'Substance'

    ACCEPT_PULL = True

    _document = flow.Parent()

    def _get_edited_object(self):
        return self._document

    def _get_context_node(self, button):
        try:
            context = self._document.get_context_node()
        except AttributeError:
            return None
        if isinstance(context, SubstanceContext):
            env = self.get_environment()

            if isinstance(env, list):
                env = env[0]

            context.install_context(env)
        return context

    def run(self, button):
        from smks_studio.utils import file

        preset_path = r"Documents\Adobe\Adobe Substance 3D Painter\assets\presets\materials"
        source_path = self.root().project().common_resources.substance_export_preset.filename.get()

        if os.path.exists(source_path):
            file_name = "{}_export_preset.spexp".format(self.root().project().name())
            file.copy_file(
                source_path,
                os.path.join(file.get_user_folder(), preset_path, file_name),
                if_exists_behavior=file.UPDATE_IF_EXISTS,
            )

        super().run(button)


