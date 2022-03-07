# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.file.blender import BlenderScene

from smks_studio.flow.common.jobs.worker.worker import FakeWorker

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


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
                    self._ingest_input(FakeBlenderWorker(), source_path, input, True)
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

    def configure_cycles_settings(self, settings, scene=None):
        import bpy

        if not scene:
            scene = bpy.context.scene

        if not settings:
            settings = dict()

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
        scene.render.use_persistent_data = True

    def apply_blender_render_settings(self, scene=None):
        from smks_studio.flow.common.dcc_scripts.blender.lighting import apply_render_settings
        import os
        import bpy

        if not scene:
            try:
                scene = bpy.context.scene
            except AttributeError:
                scene = bpy.data.scenes[0]

        logger = logging.getLogger('kabaret.smks_studio.blender')
        project = self.root().project()

        # json_file = self._task.inputs.add_input_from_file(project.common_resources.render_settings)
        # json_file = json_file.get_direct_read_path()
        # if os.path.isfile(json_file):
        #     apply_render_settings(json_file.path(), create_comp_tree=False)

        try:
            settings = self._task.get_settings().as_dict()
        except AttributeError:
            settings = dict()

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
            self.configure_cycles_settings(settings, scene)
        self.configure_render_metadata(scene)
        self.configure_compo_outputs(scene)

    def configure_compo_outputs(self, scene=None):
        import bpy
        if not scene:
            try:
                scene = bpy.context.scene
            except AttributeError:
                scene = bpy.data.scenes[0]

        layer = os.getenv("SMKS_BLENDER_RENDER_LAYER")
        render_path = bpy.context.scene.render.filepath
        if layer:
            print("Render {} into {}".format(layer, render_path))
            print("\t({})".format(bpy.context.scene.render.frame_path()))
            for view_layer in scene.view_layers:
                view_layer.use = view_layer.name == layer
        if scene.use_nodes:
            render_path = render_path.rsplit('.', 1)[0]
            for node in scene.node_tree.nodes:
                if isinstance(node, bpy.types.CompositorNodeOutputFile):
                    view_layer = ''
                    for input in node.inputs.values():
                        if input.links:
                            if input.links[0].from_socket.node:
                                view_layer = input.links[0].from_socket.node.name
                                break
                    node.base_path = render_path + '_' + view_layer
                    if any('crypto' in layer.name.lower() for layer in node.layer_slots):
                        node.base_path = node.base_path + '_Crypto'
                    node.base_path += '.####'
                    print("Render {} into {}".format(view_layer, node.base_path))

    def apply_blender_settings(self, scene=None):
        import bpy

        if not scene:
            scene = bpy.context.scene
        self.apply_blender_render_settings(scene)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.utils.file import is_image

        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import assignment
        from smks_studio.flow.common.dcc_scripts.blender import alembic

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
        elif ext == '.json' and not isinstance(input, ProductRefInput):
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

    def _init_blender_settings(self):
        import bpy

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288
        bpy.context.preferences.filepaths.use_relative_paths = False
        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'

    def configure_scene(self, worker, source_path):
        self.apply_blender_settings()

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
            self._init_blender_settings()
        else:
            bpy.ops.wm.open_mainfile(filepath=work_path)

        default_collection = blender_utils.create_collection(self.default_collection_name())
        max_inputs = len(self._task.inputs)
        for i, input in enumerate(self._task.inputs.mapped_items()):
            job.set_progress(10 + (i/max_inputs) * 75, 100, "Handle input %s" % input.file_path())
            blender_utils.set_active_collection(default_collection.name)
            self._ingest_input(worker, source_path, input, is_update)

        if not is_update:
            self.configure_scene(worker, source_path)

        blender_utils.set_active_collection(default_collection.name)

        job.set_progress(75, 100, "Saving")
        blender_utils.save_scene(work_path)

        if job.do_publish.get():
            job.set_progress(80, 100, "Publishing")
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())
