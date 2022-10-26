"""
Blender Work classes
"""
import functools
import json
import os
import logging

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.file.blender import BlenderScene

from smks_studio.flow.common.jobs.worker.worker import FakeWorker

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


def configure_blender_from_env_and_project_settings(env, project_settings, scene=None):
    """
    Find in environment if there are special keys for blender settings (especially when rendering)
    Otherwise it uses `project_settings` to configure blender

    List of env variables and settings keys:
     * SMKS_BLENDER_RENDER_ENGINE / render_engine --> CYCLES or EEVEE
     * SMKS_BLENDER_RENDER_FPS / frame_rate --> output framerate
     * SMKS_BLENDER_RENDER_WIDTH / width --> output width
     * SMKS_BLENDER_RENDER_HEIGHT / height --> output height
     * SMKS_BLENDER_RENDER_CAM / render_camera --> camera to use for rendering
     *  / render_use_simplify --> render simplify option
     * SMKS_BLENDER_RENDER_FORMAT / render_format --> output image format (e.g. 'png')

    :param collections.Mapping env: Environment variables
    :param dict project_settings: dict of key value
    :param bpy.types.Scene scene: Blender scene
    """
    import bpy
    if not scene:
        try:
            scene = bpy.context.scene
        except AttributeError:
            scene = bpy.data.scenes[0]

    def convert_bool(x):
        return x == "True" if isinstance(x, str) else bool(x)

    def get_object(x):
        return bpy.data.objects[x]

    def get_render_format(x):
        format = x.upper()
        if 'EXR' in format:
            if 'MULTI' in format:
                return "OPEN_EXR_MULTILAYER"
            return "OPEN_EXR"
        return x.upper()

    settings_appliers = [
        # env_var, settings_key, b_object, b_attribute, converter
        ("SMKS_BLENDER_RENDER_ENGINE", "render_engine", scene.render, "engine", lambda x: x),
        ("SMKS_BLENDER_RENDER_FPS", "frame_rate", scene.render, "fps", int),
        ("SMKS_BLENDER_RENDER_WIDTH", "width", scene.render, "resolution_x", int),
        ("SMKS_BLENDER_RENDER_HEIGHT", "height", scene.render, "resolution_y", int),
        ("SMKS_BLENDER_RENDER_CAM", "render_camera", scene, "camera", get_object),
        ("", "render_use_simplify", scene.render, "use_simplify", convert_bool),
        ("SMKS_BLENDER_RENDER_FORMAT", "render_format", scene.render.image_settings, "file_format",
         get_render_format),
    ]

    for applier in settings_appliers:
        setting_value = env.get(applier[0]) if applier[0] else None
        if setting_value is None:
            setting_value = project_settings.get(applier[1])
        if setting_value is not None:
            print("Apply", applier[2], applier[3], setting_value)
            try:
                setattr(applier[2], applier[3], applier[4](setting_value))
            except Exception as e:
                print("Cannot apply it", e)


class InitSettingsAction(SmksAction):

    _work = flow.Parent(2)

    def run(self, button):
        import logging
        self._work.configure_blender()
        logging.getLogger("kabaret.smks_studio.blender").info("Settings applied !")



class BuildBlenderWorkJob(BlenderJob):
    _work = flow.Parent(2)

    update = flow.BoolParam()
    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._work.build(self, worker)

    def title(self):
        return "Make {} Job".format(self._work.type_name())


class FakeBlenderWorker(FakeWorker):

    def warning(self, message):
        import bpy

        def draw(self, context):
            self.layout.label(text=message)

        bpy.ops.smks.report(icon="INFO", message=message)
        bpy.context.window_manager.popup_menu(draw, title="Warning !", icon="INFO")


class BlenderWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_build_work_job_type(self):
        return BuildBlenderWorkJob

    def update_is_available(self):
        return True

    def pre_build_work(self):
        super(BlenderWork, self).pre_build_work()
        project = self.root().project()
        json_file = self._task.inputs.add_input_from_file(project.common_resources.render_settings)

    def update(self, **kwargs):
        try:
            import bpy
        except:
            in_blender_gui = False
        else:
            in_blender_gui = (bpy.app.background is not None) and not bpy.app.background

        if in_blender_gui:
            from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

            main_source = self.main_source.get()
            default_collection = blender_utils.create_collection(self.default_collection_name())
            source_path = ''
            if main_source:
                source_path = main_source.file_path()

            errors = []
            for input in self._task.inputs.mapped_items():
                blender_utils.set_active_collection(default_collection.name)
                try:
                    self._ingest_input(FakeBlenderWorker(), source_path, input, is_update=True)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    errors.append(str(e))
            if errors:
                logging.getLogger("kabaret.smks_studio.blender").warning("Errors happened during input update:\n-%s" %
                                                                       "\n-".join(errors))
        else:
            super(BlenderWork, self).update(**kwargs)

    def configure_render_metadata(self, scene=None):
        import bpy

        if not scene:
            scene = bpy.context.scene

        scene.render.use_stamp_date = True
        scene.render.use_stamp_time = True
        scene.render.use_stamp_render_time = True
        scene.render.use_stamp_frame = True
        scene.render.use_stamp_frame_range = True
        scene.render.use_stamp_memory = True
        scene.render.use_stamp_hostname = True
        scene.render.use_stamp_camera = True
        scene.render.use_stamp_lens = True
        scene.render.use_stamp_scene = True
        scene.render.use_stamp_marker = True
        scene.render.use_stamp_filename = True

        scene.render.use_placeholder = False


    def apply_cycles_settings(self, settings, scene):
        """
        Configure cycles settings from project settings
        expected settings:
         * render_device --> CPU or GPU
        """
        render_device = settings.get("render_device")
        if render_device:
            scene.cycles.device = settings.get("render_device")

    def configure_cycles_default_settings(self, scene):
        if not scene.cycles:
            return
        scene.cycles.adaptive_threshold = 0.0001
        scene.cycles.samples = 1024
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.caustics_refractive = False
        scene.cycles.caustics_reflective = False
        scene.cycles.preview_samples = 32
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
        except (AttributeError, TypeError) as e:
            print("CYCLES DEFAULT CONF:", e)

        try:
            scene.render.tile_x = 32
            scene.render.tile_y = 32
        except AttributeError as e:  # Blender 3.0 does not use tiles anymore
            print("CYCLES DEFAULT CONF:", e)

        if scene.render.image_settings.file_format == "PNG":
            scene.render.image_settings.compression = 0
            scene.render.image_settings.color_depth = '8'

        scene.cycles.use_preview_denoising = True
        scene.render.use_persistent_data = True

    def configure_blender_render_from_project(self, scene=None):
        """
        Configure rendering settings

        Uses os environment variable and task settings (from get_settings() method)
        for configuring blender settings from this. It uses first os environment variables
        if exists (for rendering especially), otherwise it uses settings dict

        @see :py:func:`apply_settings_from_env_and_settings`
        :param bpy.types.Scene scene: if not given, it will use the current scene
        """
        import bpy

        if not scene:
            try:
                scene = bpy.context.scene
            except AttributeError:
                scene = bpy.data.scenes[0]

        try:
            settings = self._task.get_settings_dict()
        except AttributeError:
            settings = dict()

        override = os.getenv("SMKS_BLENDER_RENDER_SETTINGS_OVERRIDE")

        if override:
            print("Getting render override: {}".format(override))
            try:
                override = json.loads(override)
            except json.JSONDecoder:
                override = dict()

            settings.update(override)

        configure_blender_from_env_and_project_settings(os.environ, settings, scene)

        if scene.render.engine == "CYCLES":
            self.apply_cycles_settings(settings, scene)

        self.configure_render_metadata(scene)
        self.configure_compo_outputs(scene)

    def _configure_compo_node_path(self, node, render_path):
        """
        Configures node from compo tree and define their path from
        render_path and the layer their are connected to
        If there are crypto pass in the node, the path will contain "_Crypto" in addition
        """
        view_layer = ''
        for input in node.inputs.values():
            if input.links:
                if input.links[0].from_socket.node:
                    try:
                        view_layer = input.links[0].from_socket.node.layer
                    except ValueError:
                        view_layer = input.links[0].from_socket.node.name
                    else:
                        break

        if not node.base_path.endswith(view_layer):
            node.base_path = render_path + '_' + view_layer

        if any('crypto' in layer.name.lower() for layer in node.layer_slots):
            node.base_path = node.base_path + '_Crypto'
        node.base_path += '.####'
        return view_layer, node.base_path

    def configure_compo_outputs(self, scene=None):
        """
        Blender does not configure compo output nodes when rendering so we have
        to configure it automatically from the current render path
        Also Blender does not give option for rendering a specific layer, so
        if the environment variable SMKS_BLENDER_RENDER_LAYER is set, we enable
        the rendering only for the corresponding layer
        Since the actual rendered file comes from the compositing outputs, we
        remove the rough frames at the end of process
        """
        import tempfile
        import bpy
        from bpy.app.handlers import persistent

        if not scene:
            try:
                scene = bpy.context.scene
            except AttributeError:
                scene = bpy.data.scenes[0]

        # Active a specific layer if defined by the environment
        layer = os.getenv("SMKS_BLENDER_RENDER_LAYER")
        render_path = scene.render.filepath
        if layer:
            print("Render {} into {}".format(layer, render_path))

            for view_layer in scene.view_layers:
                view_layer.use = view_layer.name == layer
                print("\t", "Layer ", view_layer, view_layer.use)

        # Configure compositing outputs
        if scene.use_nodes and bpy.app.background:
            render_path = render_path.rsplit('.', 1)[0]

            rendered_node = None
            for node in scene.node_tree.nodes:
                if isinstance(node, bpy.types.CompositorNodeOutputFile):
                    view_layer, path = self._configure_compo_node_path(node, render_path)
                    print(view_layer, layer)
                    if layer not in view_layer:
                        node.mute = True
                    else:
                        print("Render {} into {}".format(view_layer, node.base_path))
                        node.mute = False
                        rendered_node = node

            if not rendered_node:
                raise RuntimeError("There is no Output node for ", layer)

            self._rendered = set()  # ugly but well... i'm lazy

            @persistent
            def register_current_frame(scene):
                for node in scene.node_tree.nodes:
                    if isinstance(node, bpy.types.CompositorNodeOutputFile):
                        if not node.mute:
                            print("COMPO rendered to", node.base_path,
                                    len(os.listdir(os.path.dirname(node.base_path))))
                self._rendered.add(scene.render.frame_path())
                scene.render.filepath = ""

            @persistent
            def remove_rough_render(scene):
                for rendered in self._rendered:
                    try:
                        os.remove(rendered)
                    except OSError as e:
                        print("Cannot remove {}".format(os.path.abspath(rendered)))
                    else:
                        print("{} Removed".format(os.path.abspath(rendered)))

            bpy.app.handlers.frame_change_post.append(register_current_frame)
            bpy.app.handlers.render_complete.append(remove_rough_render)
        print("\t({})".format(bpy.context.scene.render.frame_path()))

    def configure_blender(self, scene=None):
        """
        Configure Blender settings, especially rendering settings
        """
        import bpy
        if not scene:
            scene = bpy.context.scene or bpy.data.scenes[0]
        self.configure_blender_render_from_project(scene)
        self.configure_cycles_default_settings(scene)

        # Old copy pasta, maybe we need to clean it because it's already done
        scene.view_layers[0].name = "All"

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.utils.file import is_image

        from smks_studio.flow.supa_nexus.dpa.file.input import (
            ProductRefInput, VersionableRefInput
        )

        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import assignment
        from smks_studio.flow.common.dcc_scripts.blender import alembic
        from smks_studio.flow.common.dcc_scripts.blender.lighting import apply_render_settings_from_json_file

        input_path = input.file_path()
        ext = os.path.splitext(input_path)[1]
        asset_name = self._asset.name()

        namespace = ''
        try:
            namespace = input.namespace.get()
        except AttributeError as e:
            pass
        print(input, input_path)

        prefix = "%s_%s:" % (self._asset.ASSET_SHORT_TYPE.upper(), self._asset.name().upper())
        if ext == '.abc':
            if namespace and is_update:
                collection = blender_utils.find_collection(namespace)
                if collection and len(collection.all_objects):
                    return
            alembic.import_alembic(input_path, namespace)
        elif ext == '.blend':
            if namespace and is_update:
                collection = blender_utils.find_collection(namespace)
                if collection and len(collection.all_objects):
                    print("SKIP IMPORT of {}:{}".format(namespace, input))
                    return
            blender_utils.reference_external_scene(input_path, id=namespace,
                                                   library_override=True,
                                                   messager=worker.message)
            blender_utils.load_external_scene_markers(input_path)
        elif ext == '.json':
            if isinstance(input, VersionableRefInput) \
                    and "render" in input.file.get().name():
                apply_render_settings_from_json_file(input_path, create_comp_tree=False)
            else:
                try:
                    return assignment.make_shader_from_json(input_path, material_prefix=prefix)
                except Exception as e:
                    import traceback
                    worker.warning("Error when reading %s: %s" % (os.path.basename(input_path), e))
                    traceback.print_exc()
        elif is_image(input_path):
            blender_utils.add_image(input_path)
        elif isinstance(input, ProductRefInput):
            product = input.product.get()
            if isinstance(product, TexturesFolderProduct):
                texture_path = product.folder.get_direct_read_path()
                blender_utils.add_images(texture_path)

    def pre_configure_scene(self, worker, source_path):
        """
        Called when building scene to configure some settings of the scene or
        in blender
        """
        self.configure_blender()

    def default_namespace(self):
        """
        Prefix to use for blender object, e.g. CH_Yolo:left_arm, it allow to
        get unique name when more than one asset are referenced/imported
        """
        try:
            return "%s_%s:" % (self._asset.ASSET_SHORT_TYPE, self._asset.name())
        except AttributeError:
            return "%s:" % self._asset.name()

    def default_collection_name(self):
        return self.default_namespace() + "MODEL"

    def post_configure_scene(self, job, worker):
        import json
        from smks_studio.flow.common.dcc_scripts.blender.utils import set_file_outputs_from_dict
        render_layers = self.root().project().common_resources.render_layers
        render_layers_path = render_layers.get_direct_read_path()

        if not render_layers_path or not os.path.isfile(render_layers_path):
            worker.warning("Cannot apply file outputs, cannot find Render Layers JSON")
            return
        worker.message("Apply file outputs from {}".format(render_layers.path()))
        with open(render_layers_path, 'r') as layers_file:
            file_outputs = json.load(layers_file)

        set_file_outputs_from_dict(file_outputs)

    def build(self, job, worker):
        """
        One of the main methods, it is used in the initialisation process/job to build the file.
        Use worker to notify the progression of your build
        It's run in a blender (without GUI) process so you can use bpy
        :param LocalJob job: the Job object describing and running the initialisation process
        :param worker.WorkerSession worker: Kabaret session which host the job
        """
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        import bpy

        is_update = job.update.get()
        self.file.add_to_versioning()

        work_path = self.file.working_path()
        main_source = self.main_source.get()
        source_path = ''
        if main_source:
            source_path = main_source.file_path()

        job.set_progress(0, 100, "Initialize")

        if not is_update or not os.path.isfile(work_path):
            blender_utils.remove_all()
            if os.path.isfile(source_path) and source_path.endswith('.blend'):
                bpy.ops.wm.open_mainfile(filepath=source_path)
        else:
            bpy.ops.wm.open_mainfile(filepath=work_path)

        if not is_update:
            self.pre_configure_scene(worker, source_path)

        default_collection = blender_utils.create_collection(self.default_collection_name())

        max_inputs = len(self._task.inputs)
        for i, input in enumerate(self._task.inputs.mapped_items()):
            job.set_progress(10 + (i/max_inputs) * 75, 100, "Handle input %s" % input.file_path())
            input_path = input.file_path()
            if not os.path.exists(input_path):
                worker.warning("Cannot use input {}: {} does not exist".format(
                    input.namespace.get(), input_path
                ))
                continue
            blender_utils.set_active_collection(default_collection.name)
            self._ingest_input(worker, source_path, input, is_update)

        blender_utils.set_active_collection(default_collection.name)

        job.set_progress(75, 100, "Saving")
        blender_utils.save_scene(work_path)

        if job.do_publish.get():
            job.set_progress(80, 100, "Publishing")
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

