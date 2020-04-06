import logging
import os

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
        logging.getLogger('kabaret.smks_studio.blender').debug("No Context to Load")


class BlenderEdit(EditAction):

    ICON = 'blender'

    EDITOR_NAME = 'Blender'

    _scene = flow.Parent()
    _blender_context = flow.Child(BlenderContext)

    @classmethod
    def get_default_executable(cls, button):
        return r"I:\bin\Blender Foundation\Blender\blender.exe"

    def initialize_blender_template(self, button):
        """
        Initialize blender template by copying the template folder into blender folder,
        if there is no blender template, do nothing
        :return: the name of the template
        """
        return ""

    def _get_edited_path(self, button):
        return self._get_edited_object().filename.get()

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
        blender_object = self._get_edited_object()

        if template:
            args += ["--app-template", template]

        if self.is_batch_mode(button):
            args += ['-b', "--debug-python", "--python", run_worker.__file__.replace(".pyc", ".py")]
        else:
            args += ["--python", run_startup.__file__.replace(".pyc", ".py")]

        if blender_object and blender_object.exists.get():
            args.append(blender_object.filename.get())

        return args + ["--"] + self._get_blender_arguments(button)


@ExtensionBasedEditAction.add_editor
class BlenderEditor(AbstractEditor):
    LABEL = 'Blender'
    EDITOR_NAME = 'Blender'

    @classmethod
    def accepts_extension(cls, extension):
        return extension in ("blend", )

    def get_default_executable(self):
        return r"I:\bin\Blender Foundation\Blender\blender.exe"


class ExportBABAction(flow.Action):

    preset = flow.Param("Default")
    output_path = flow.Param("")

    CANCEL, OK = "Cancel", "Export !"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return []

    def run(self, button):
        if button == self.CANCEL:
            return
        print("You click on me ! Awesome ! %s" % self.output_path.get())


class BABBlenderContext(BlenderContext):

    _bab_action = flow.Parent()

    export = flow.Child(ExportBABAction)

    def load(self):
        import bpy
        import sys

        from smks_studio.flow.organ.organ_procs.blender import utils

        argv = sys.argv
        argv = argv[argv.index("--") + 1:]

        settings = self._bab_action.get_settings_dict()
        utils.apply_settings(settings)

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True

        bpy.context.preferences.system.memory_cache_limit = 12288
        proxy_dir = os.path.expanduser("~/Documents/blender/cache/%s" % self.root().project().name())
        try:
            os.makedirs(proxy_dir)
        except OSError:
            pass
        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.context.scene.sequence_editor.proxy_dir = proxy_dir
        images = list(self._bab_action.get_images(argv))
        utils.import_media(images)
        if not self._bab_action.is_batch_mode(''):
            if "Default" in bpy.data.screens:
                for area in bpy.data.screens["Default"].areas:
                    for space in area.spaces:
                        if isinstance(space, bpy.types.SpaceSequenceEditor):
                            space.proxy_render_size = "PROXY_50"
            bpy.ops.sequencer.rebuild_proxy()


class BABBlenderEdit(BlenderEdit):

    OK = 'Open BAB'
    _blender_context = flow.Child(BABBlenderContext)

    def allow_context(self, context):
        try:
            next(iter(self.get_images([])))
            return True
        except StopIteration:
            return False

    def get_images(self, argv):
        """
        :param argv: arguments passed to Blender
        :return: list of tuples describing images sequences to load ( path, start, end, name, position, metadata dict )
        """
        raise NotImplementedError()

    def needs_dialog(self):
        return False

    def get_buttons(self):
        return [self.OK]

    def initialize_blender_template(self, button):
        import smks_studio.flow.organ.organ_procs.blender.bab as bab_template
        import shutil
        executable, blender_dir = self.get_blender(button)

        template_directory = os.path.join(blender_dir, "scripts", "startup", "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)
        try:
            os.makedirs(os.path.dirname(template_directory))
        except OSError:
            pass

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

