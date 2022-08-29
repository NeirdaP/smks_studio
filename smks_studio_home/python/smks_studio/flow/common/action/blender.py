import logging
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_kabaret.flow import SmksObject, SmksAction

from .edit_action import EditAction, ExtensionBasedEditAction, AbstractEditor


class SupaSaveAction(SmksAction):
    """
    Action that save the blender scene and publish the scene (and validate if the param is True)
    """
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    publish_message = flow.Param('')
    validate = flow.Param(True).ui(editor='bool')
    supervisor_review = flow.BoolParam(False).ui("Sets Status to SUP REV")

    OK = "Publish"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        from smks_studio.flow.common.dcc_scripts.blender import utils

        work_file = self.get_work_file()
        try:
            work_file_path = work_file.working_path()
        except AttributeError:
            logger = logging.getLogger('kabaret.smks_studio.blender')
            logger.info("No working path has been founded")
            return [self.CANCEL]
        else:
            utils.save_scene(filepath=work_file_path)
        return super(SupaSaveAction, self).get_buttons()

    def get_work_file(self):
        """
        Try to get the working file with Burrow's nomenclature
        :return: The working file
        """
        try:
            work_file = self._work.file
        except AttributeError:
            logger = logging.getLogger('kabaret.smks_studio.blender')
            logger.info("No work file has been founded in {}, are you out of the pipeline ?", self._work)
        else:
            return work_file

    def run(self, button):
        if button == "Cancel":
            return
        
        if self.publish_message.get() == '':
            logger = logging.getLogger('kabaret.smks_studio.blender')
            logger.info("You need to write a publish message to publish")
            return

        work_file = self.get_work_file()
        work_file.do_publish(publish_message=self.publish_message.get(), also_validate=self.validate.get())
        self._work.touch()

        smks_task_statuses = self.root().project().admin.task_statuses
        task_tracker = self._work.get_task().status
        status = smks_task_statuses.work_in_progress.get().upper()
        if self.supervisor_review.get():
            status = smks_task_statuses.supervisor_review.get().upper()

        task_tracker.publish_status(status, self.publish_message.get())


class BlenderContext(SmksObject):

    _task = flow.Parent(4)
    _blender_edit = flow.Parent()
    _work = flow.Parent()

    supa_save = flow.Child(SupaSaveAction)

    def print_render_config(self, scene):
        import bpy
        cprefs = bpy.context.preferences.addons['cycles'].preferences
        print("RENDER CONFIG\n\tEngine", scene.render.engine,
              "\n\tDevice", scene.cycles.device,
              "\n\tGPU", cprefs.compute_device_type,
              [device for device in cprefs.devices if device.use])

    def render_handler(self, scene):
        import sys
        import bpy

        print("\n" * 4, "RENDER INIT {}".format(scene))
        if os.environ.get("SMKS_BLENDER_USE_SCENE_SETTINGS", "True") == "True":
            self._work.configure_compo_outputs(scene)
        else:
            self._work.configure_blender_render_from_project(scene)
        self.print_render_config(scene)
        metadata = os.environ.get('SMKS_BLENDER_RENDER_METADATA')
        if metadata:
            scene.render.use_stamp_note = True
            bpy.context.scene.render.stamp_note_text = metadata
        print("\n" * 4)
        sys.stdout.flush()

    def load(self):
        """
        Function called when blender is kabaret session is loaded
        """
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from bpy.app.handlers import persistent

        utils.force_absolute_path(True)

        if not bpy.app.background:
            self.configure_scene()
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")
            session.create_view(bl_space_type="NODE_EDITOR")
            self.render_handler(bpy.context.scene)
            self.load_addons()
        else:
            @persistent
            def render_handler(scene):
                self.render_handler(scene)

            bpy.app.handlers.render_init.append(render_handler)

    def load_addons(self):
        """
        Load add ons inside the Blender Add On Folder
        """
        import bpy
        # Todo: Get the folder in an other way if we wants other Blender env
        addon_folder = self.root().project().get_environment("Blender").addon_folder.get()
        for file in os.scandir(addon_folder):  # type: os.DirEntry
            # Need the option overwrite set to True to not have operator error
            bpy.ops.preferences.addon_install(overwrite=True, filepath=os.path.normpath(file.path))
            module_name = os.path.basename(file.path).split(".")[0]
            bpy.ops.preferences.addon_enable(module=module_name)

    def configure_scene(self):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        import bpy
        logger = logging.getLogger('kabaret.smks_studio.blender')
        # We set the viewports to wireframe to optimize the opening of Blender
        logger.info("Set viewports to Solid")
        current_shading_types = utils.get_viewports_shading_type()
        utils.set_viewports_shading_type(len(current_shading_types) * ['SOLID'])

        logger.info("Make background not transparent")
        bpy.context.scene.render.film_transparent = False


class DefaultBlenderContext(BlenderContext):

    def configure_blender(self):
        import os
        import bpy

        logger = logging.getLogger('kabaret.smks_studio.blender')

        try:
            settings = self._task.get_settings().as_dict()
        except AttributeError:
            logger.warning("Cannot find settings !")
            return

        scene = bpy.context.scene
        engine = os.getenv("SMKS_BLENDER_RENDER_ENGINE")
        if engine:
            scene.render.engine = engine
        else:
            scene.render.engine = settings.get("render_engine", "CYCLES")

        frame_rate = os.getenv("SMKS_BLENDER_RENDER_FPS")
        if frame_rate:
            scene.render.fps = int(frame_rate)
        else:
            scene.render.fps = settings.get("frame_rate", 25)

        width = os.getenv("SMKS_BLENDER_RENDER_WIDTH")
        if width:
            scene.render.resolution_x = int(width)
        else:
            scene.render.resolution_x = settings.get("width", 1920)

        height = os.getenv("SMKS_BLENDER_RENDER_HEIGHT")
        if height:
            scene.render.resolution_y = int(height)
        else:
            scene.render.resolution_y = settings.get("height", 1080)

        cam = os.getenv("SMKS_BLENDER_RENDER_CAM")
        if cam:
            try:
                scene.camera = bpy.data.objects[cam]
            except KeyError:
                logger.warning("Cannot find camera %s" % cam)

        format = os.getenv("SMKS_BLENDER_RENDER_FORMAT")

        if not format:
            format = settings.get("render_format", "png")

        format = format.upper()
        scene.render.image_settings.file_format = format
        if format == "PNG":
            scene.render.image_settings.compression = 0
            scene.render.image_settings.color_depth = '8'

        if scene.render.engine == "CYCLES":
            scene.cycles.device = settings.get("render_device", "CPU")

            scene.cycles.adaptive_threshold = settings.get("render_adaptive_threshold", 0.0001)
            scene.cycles.use_adaptive_sampling = True
            scene.cycles.samples = settings.get("render_samples", 1024)
            scene.cycles.preview_samples = 32

            try:
                scene.render.tile_x = settings.get("render_tiles_size", 32)
                scene.render.tile_y = settings.get("render_tiles_size", 32)
            except AttributeError:  # Blender 3.0 does not use tiles anymore
                pass

            scene.cycles.caustics_refractive = False
            scene.cycles.caustics_reflective = False
            scene.cycles.volume_bounces = 0
            scene.cycles.transmission_bounces = 4
            scene.cycles.transparent_max_bounces = 4
            scene.cycles.transmission_bounces = 4
            scene.cycles.use_animated_seed = True
            scene.cycles.use_denoising = True
            try:
                if scene.cycles.device == "CPU":
                    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
                else:
                    scene.cycles.denoiser = 'OPTIX'
            except Exception as e:
                print(e)
            scene.cycles.use_preview_denoising = True

    def load(self):
        super(DefaultBlenderContext, self).load()
        self.configure_blender()


class BlenderEdit(EditAction):

    ICON = 'blender'

    EDITOR_NAME = 'Blender'
    ACCEPT_PULL = True

    _scene = flow.Parent()
    _default_context = flow.Child(DefaultBlenderContext)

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

    def get_environment_dict(self, button, for_rendering=False):
        from smks_studio.flow.common.dcc_scripts.blender import blender_scripts

        import sys
        import socket  # socket is imported from native Lib

        env = super(BlenderEdit, self).get_environment_dict(button, for_rendering)
        python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__))).lower()

        python_path = set(sys.path + env.get("PYTHONPATH", "").split(';'))

        PYTHONPATH = [
            os.path.abspath(path) for path in python_path
            if python_dir not in os.path.realpath(path).lower()
        ]
        env["PYTHONPATH"] = ';'.join(PYTHONPATH)

        if not self.is_batch_mode(button):
            env["BLENDER_USER_SCRIPTS"] = os.path.dirname(blender_scripts.__file__)

        return env

    def _get_context_node(self, button):
        try:
            object = self._get_edited_object()
            return object.get_context_node()
        except:
            return None

    def _get_command_args(self, button):
        from smks_studio.flow.common.dcc_scripts.blender.process import run_worker

        executable, blender_dir = self.get_blender(button)
        template = self.initialize_blender_template(button)

        args = [executable]

        if template:
            args += ["--app-template", template]

        if self.is_batch_mode(button):
            args += ['-b', "--log-level", "-1",
                     "--debug-python", "--python", run_worker.__file__.replace(".pyc", ".py")]

        if self.root().session().debug_mode:
            args += ["--debug-python", "--start-console", "--log-level", "-1", "--debug"]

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

    param1 = flow.Param(1)

    _bab_action = flow.Parent()

    def load(self):
        import bpy
        import sys
        import threading

        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BABBlenderContext, self).load()

        proxy_dir = os.path.expanduser("~/Documents/blender/cache/%s" % self.root().project().name())
        try:
            os.makedirs(proxy_dir)
        except OSError:
            pass

        settings = self._bab_action.get_settings_dict()
        utils.apply_settings(settings)
        bpy.context.preferences.system.memory_cache_limit = 12288

        for scene in bpy.data.scenes:
            try:
                scene.sequence_editor.use_cache_final = False
            except AttributeError:
                pass
            else:
                scene.sequence_editor.use_cache_raw = True
                scene.sequence_editor.proxy_storage = 'PROJECT'
                scene.sequence_editor.proxy_dir = proxy_dir

        if not self._bab_action.is_batch_mode(''):
            if "Default" in bpy.data.screens:
                for area in bpy.data.screens["Default"].areas:
                    for space in area.spaces:
                        if isinstance(space, bpy.types.SpaceSequenceEditor):
                            space.proxy_render_size = "PROXY_50"

            threading.Timer(1.0, bpy.ops.sequencer.rebuild_proxy).start()

            session = self.root().session()
            session.create_view(bl_space_type="SEQUENCE_EDITOR")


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

    def initialize_blender_template(self, button):
        import smks_studio.flow.common.dcc_scripts.blender.bab as bab_template
        import shutil

        blender, blender_dir = self.get_blender(button)

        template_directory = os.path.join(blender_dir, "scripts", "blender_scripts",
                                          "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)
        return "SMKS_BAB"

    def _get_context_node(self, button):
        return self._blender_context

    def get_environment_dict(self, button, for_rendering=False):
        env = super(BABBlenderEdit, self).get_environment_dict(button, for_rendering)
        env["KABARET_CONTEXT_OID"] = str(self._blender_context.oid())
        return env

