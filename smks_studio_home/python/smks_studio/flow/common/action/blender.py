"""
.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_kabaret.flow import SmksObject

from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class BlenderContext(SmksObject):

    _blender_edit = flow.Parent()

    def load(self):
        """
        function called when blender is kabaret session is loaded
        """
        pass
        # if not self._blender_edit.is_batch_mode(''):
        #     session = self.root().session()
        #     session.create_view(bl_space_type="SEQUENCE_EDITOR")


class BlenderEdit(EditAction):

    ICON = 'blender'

    EDITOR_NAME = 'Blender'

    _scene = flow.Parent()
    _blender_context = flow.Child(BlenderContext)

    @classmethod
    def get_default_executable(cls, button):
        return r"I:\bin\blender\VALID\blender.exe"

    def initialize_blender_template(self, button):
        """
        Initialize blender template by copying the template folder into blender folder,
        if there is no blender template, do nothing
        :return: the name of the template
        """
        return ""

    def _get_edited_object(self):
        return self._scene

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

    def _get_command_args(self, button):
        from smks_studio.flow.organ.organ_procs.blender import run_startup, run_worker

        executable, blender_dir = self.get_blender(button)
        template = self.initialize_blender_template(button)

        args = [executable]

        if template:
            args += ["--app-template", template]

        if self.is_batch_mode(button):
            args.append('-b')
            if logging.getLogger('kabaret.smks_studio.blender').level == logging.DEBUG:
                args.append("--debug-python")
            args += ["--python", run_worker.__file__.replace(".pyc", ".py")]
        else:
            args += ["--python", run_startup.__file__.replace(".pyc", ".py")]

        edited_path = self._get_edited_path(button)
        if edited_path:
            args.append(edited_path)

        additional_args = self._get_blender_arguments(button)
        if additional_args:
            additional_args = ["--"] + additional_args

        return args + additional_args


@ExtensionBasedEditAction.add_editor
class BlenderEditor(AbstractEditor):
    LABEL = 'Blender'
    EDITOR_NAME = 'Blender'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ("blend", )

    def get_default_executable(self):
        return BlenderEdit.get_default_executable('')


class BABBlenderContext(BlenderContext):

    _bab_action = flow.Parent()

    def load(self):
        import bpy
        import sys
        import threading

        from smks_studio.flow.organ.organ_procs.blender import utils

        super(BABBlenderContext, self).load()
        argv = sys.argv
        argv = argv[argv.index("--") + 1:]
        images = list(self._bab_action.get_images(argv))

        settings = self._bab_action.get_settings_dict()
        utils.apply_settings(settings)

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True

        bpy.context.preferences.system.memory_cache_limit = 12288
        try:
            user_path = os.environ["USERPROFILE"]
        except KeyError:
            user_path = os.path.expanduser('~')
        proxy_dir = os.path.join(user_path, "Documents/blender/cache/%s" % self.root().project().name())
        try:
            os.makedirs(proxy_dir)
        except OSError:
            pass
        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.context.scene.sequence_editor.proxy_dir = proxy_dir

        if images:
            utils.import_media(images)

        if not self._bab_action.is_batch_mode(''):
            if "Default" in bpy.data.screens:
                for area in bpy.data.screens["Default"].areas:
                    for space in area.spaces:
                        if isinstance(space, bpy.types.SpaceSequenceEditor):
                            space.proxy_render_size = "PROXY_50"

            threading.Thread(target=bpy.ops.sequencer.rebuild_proxy).start()


class BABBlenderEdit(BlenderEdit):

    OK = 'Open BAB'
    _blender_context = flow.Child(BABBlenderContext)

    def allow_context(self, context):
        return os.path.isfile(self._get_edited_path(''))

    def get_images(self, argv):
        """
        List of images used to create the BAB, if no image is returned, the existing BAB is not modified
        :param argv: arguments passed to Blender
        :return: list of tuples describing images sequences to load ( path, start, end, name, position, metadata dict )
        """
        return []

    def needs_dialog(self):
        return False

    def get_buttons(self):
        return [self.OK]

    def initialize_blender_template(self, button):
        import smks_studio.flow.organ.organ_procs.blender.bab as bab_template
        import shutil

        blender, blender_dir = self.get_blender(button)

        template_directory = os.path.join(blender_dir, "scripts", "startup",
                                          "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)
        return "SMKS_BAB"

    def _get_context_node(self, button):
        return self._blender_context

    def get_environment_dict(self, button, for_rendering=False):
        import smks_studio
        env = super(BABBlenderEdit, self).get_environment_dict(button, for_rendering)
        env["KABARET_CONTEXT_OID"] = str(self._blender_context.oid())
        env["PYTHONPATH"] = os.path.dirname(os.path.dirname(smks_studio.__file__))
        return env

