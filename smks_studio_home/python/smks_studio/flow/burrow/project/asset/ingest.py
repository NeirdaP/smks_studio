# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import time
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.product import Products, FolderProduct

from smks_studio.flow.common.action.edit_action import ExploreEditAction

from smks_studio.utils.file import is_image, is_video, file_size

from .asset_task import AssetProductTask
from .lookdev import BlenderLookdevTask


class IngestFolderProduct(FolderProduct):
    TYPENAME = 'Ingest'


class IngestAction(SmksAction):
    _task = flow.Parent()
    source_folder = flow.Param("").ui(editor="path", mode="d")

    DEFAULT_MESSAGE = "Update Asset from receptions"
    OK = 'Ingest'

    def __init__(self, parent, name):
        super(IngestAction, self).__init__(parent, name)
        self._ingest_process = None

    def get_buttons(self):
        if self._ingest_process and self._ingest_process.is_alive():
            self.set_warning_message("An ingest process is already being processed !")
            return [self.CANCEL]
        return super(IngestAction, self).get_buttons()

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        folder = self.source_folder.get()
        self._ingest_process = threading.Thread(target=self._task.ingest, args=[folder, True])
        self._ingest_process.start()


class ExploreIngestSource(ExploreEditAction):
    _ingest = flow.Parent()

    def allow_context(self, context):
        if super(ExploreIngestSource, self).allow_context(context):
            return os.path.isdir(self._ingest.source_folder.get())
        return False

    def _get_edited_path(self, button):
        return self._ingest.source_folder.get()


class IngestOutputs(Products):
    _task = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return IngestFolderProduct

    def add(self, basename, object_type=None):
        if not basename:
            basename = self._task.get_default_work_name()
        return super(IngestOutputs, self).add(basename, object_type)


class IngestTask(AssetProductTask):
    TYPENAME = 'Ingest'
    TASK_SHORT_TYPE = ""

    TO_HANDLE_STATUS = ("TODO", "RTK TECH",)

    _asset = flow.Parent(2)
    _assets = flow.Parent(3)

    source_folder = flow.Param("").ui(editable=False)
    ingest_folder = flow.Child(IngestAction)
    explore_source = flow.Child(ExploreIngestSource)

    inputs = copy_child(AssetProductTask.inputs).ui(hidden=True)
    works = copy_child(AssetProductTask.works).ui(hidden=True)
    outputs = flow.Child(IngestOutputs).ui(hidden=True)

    def __init__(self, parent, name):
        super(IngestTask, self).__init__(parent, name)
        self.textures_lib = self.root().project().common_resources.library.textures_lib

    def available_product_types(self):
        return [IngestFolderProduct]

    def _ingest_design(self, root, files, handled, progress_visitor):
        try:
            reference_task = self._asset.get_task("Reference")
        except flow.MappedNameError:
            pass
        else:
            references = []
            nb_files = float(len(files))
            for j, file in enumerate(files):
                progress_visitor("Updating Kitsu refs with %s" % file, j / nb_files)
                if is_image(file) or is_video(file):
                    file_path = os.path.join(root, file)

                    try:
                        references.append(file_path)
                    except ValueError:
                        handled[file_path] = []
            if references:
                sent = reference_task._references.add_references_from_file(references, True,
                                                                           True, status="Supervisor review")
                for path in sent:
                    handled[path] = ["Update Kitsu"]
                return reference_task
        return None

    def _ingest_surfacing(self):
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.burrow.project.asset.surfacing import SurfacingTask

        try:
            surfacing_task = self._asset.get_task(SurfacingTask.TYPENAME)
        except flow.MappedNameError:
            surfacing_task = self._asset.add_task(SurfacingTask.TYPENAME, SurfacingTask)

        textures_product = surfacing_task.get_product_of_type(TexturesFolderProduct, create=True)
        textures_product.folder.create_new_version('', False)
        return textures_product

    def _ingest_setup(self, root, files, handled, progress_visitor):
        from ...work_files.maya.setup import MayaSetupWork
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic, SetupTask
        from smks_studio.flow.burrow.products.maya import MayaProduct

        setup_work = None
        setup_product = None
        baked_product = None
        setup_task = None

        try:
            setup_task = self._asset.get_task("Setup")
        except flow.MappedNameError:
            setup_task = self._asset.add_task("Setup", SetupTask)

        ani_uv = ''
        ani = ''
        for file in files:
            file_basename = file[:-3]
            file_path = os.path.join(root, file)
            handled[file_path] = []
            if file_basename.endswith("ANI_uv"):
                ani_uv = file_path
            elif file_basename.endswith("ANI"):
                ani = file_path

        ani_input = ani_uv or ani
        if ani_input:
            progress_visitor("Ingest %s" % ani_input, 0.2)
            try:
                input = setup_task.inputs.add_input_from_file(ani_input)
            except (flow.MappedNameError, ValueError):
                input = setup_task.inputs.mapped_items(page_size=1, page_num=0)[0]

            works = setup_task.works.mapped_items()
            for work in works:
                if isinstance(work, MayaSetupWork):
                    setup_work = work
                    break
            if not setup_work:
                setup_work = setup_task.works.add_work_from(input, MayaSetupWork)

            setup_work.main_source.set(input)

            products = setup_task.outputs.mapped_items()

            for product in products:
                if isinstance(product, MayaModAlembic):
                    baked_product = product
                elif isinstance(product, MayaProduct):
                    setup_product = product

            if not setup_product:
                setup_product = setup_task.outputs.add_product_from(setup_work, MayaProduct)

            if not baked_product:
                baked_product = setup_task.outputs.add_product_from(setup_work, MayaModAlembic)
            progress_visitor("Ingest %s" % ani_input, 0.6)

            handled[ani_input].append(setup_work.file.path())
            handled[ani_input].append(setup_product.file.path())
            handled[ani_input].append(baked_product.file.path())
        return setup_task, setup_work, setup_product, baked_product

    def _list_dependencies_from_data(self, lib_root, data_path, data, maps, dependencies, assets=None):
        import shutil
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct

        for key, value in data.items():
            if key == 'map':
                assets_map = self.root().project().assets
                path = value
                if '/' in value:
                    splitted_path = path.split('/')
                    asset_name = splitted_path[2]
                    if not assets:
                        assets = dict()
                        for name in assets_map.mapped_names():
                            assets[name.upper()] = name
                    path = os.path.join(lib_root, path)
                    if not os.path.isfile(path):
                        path = path.replace('_lnf.', '.')
                    map_name = os.path.basename(path)

                    try:
                        surfacing = assets_map.get_mapped(assets[asset_name.upper()]).get_task('Surfacing')
                    except (KeyError, ValueError):
                        if os.path.isfile(path):
                            path = self.textures_lib.add_file(path, asset_name)
                            dependencies.add(path)
                    else:
                        for product in surfacing.outputs.mapped_items():
                            new_path = ''
                            if isinstance(product, TexturesFolderProduct):
                                if product.files_list.has_key(map_name):
                                    new_path = product.files_list.get_key(map_name)
                            if new_path:
                                path = new_path
                                dependencies.add(product)
                                break
                maps[data_path + '/' + key] = path
            elif isinstance(value, dict):
                self._list_dependencies_from_data(lib_root, data_path + '/' + key, value,
                                                  maps, dependencies, assets)
            elif isinstance(value, list):
                for i, sub_value in enumerate(value):
                    if isinstance(sub_value, dict):
                        self._list_dependencies_from_data(lib_root, data_path + '/' + key + '/%d' % i, sub_value,
                                                          maps, dependencies, assets)

    def list_dependencies_from_assignment_file(self, file_path):
        import json

        lib_root = os.path.realpath(file_path + '/../../../../..')
        maps = dict()
        dependencies = set()
        with open(file_path) as fp:
            data = json.load(fp)
            self._list_dependencies_from_data(lib_root, '', data, maps, dependencies)
        return maps, dependencies

    def _ingest_surfacing_sub_folder(self, root, files, textures_product, handled, copies_to_process, progress_visitor):
        from smks_studio.flow.burrow.products.images import TexturesFolder

        handled[root] = []
        step = 0
        max_step = len(files)
        assignment_file = None

        for file in files:
            progress_visitor("Ingest %s" % file, step / max_step)
            file_path = os.path.join(root, file)
            if is_image(file):
                if file.rsplit('.', 1)[-1] in ('png', 'jpg', 'jpeg'):
                    quality_folder = TexturesFolder.LOW_DIR
                else:
                    quality_folder = TexturesFolder.HIGH_DIR
                texture_path = textures_product.add_texture(os.path.basename(file), quality_folder)
                copies_to_process.append((file_path, texture_path))
                handled[root].append(texture_path)
            elif file.endswith('.json'):
                assignment_file = file_path
            else:
                handled[file_path] = []
        if not handled[root]:
            del handled[root]

        return assignment_file

    def ingest(self, source_folder='', wait_jobs=False):
        import tempfile
        import shutil
        from . import CharTask
        from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork
        from smks_studio.flow.burrow.project.asset.surfacing import TexturesFolderProduct
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic, MayaProduct

        asset_prod_id = self._asset._prod_tracker_id.get()
        prod_id = self._prod_tracker_id.get()
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.ingest")
        asset_name = self._asset.name()

        if prod_id:
            try:
                status = self.status.get()
            except:
                pass
            else:
                if status not in self.TO_HANDLE_STATUS:
                    logger.info("%s ingest skipped: status is %s" % (asset_name, status))
                    return

        if asset_prod_id:
            casting = prod_tracker.get_asset_casting(asset_prod_id)
            casted = []
            for asset_name, asset_id in casting:
                if not asset_name:
                    continue
                try:
                    asset_object = self._assets.get_mapped(asset_name)
                except flow.MappedNameError:
                    pass
                else:
                    casted.append(asset_object)
                    asset_object.get_task("Ingest").ingest(wait_jobs=True)
                    mod_product = None
                    setup_product = None
                    for output in asset_object.get_task("Setup").outputs.mapped_items():
                        if isinstance(output, MayaModAlembic):
                            mod_product = output
                        elif isinstance(output, MayaProduct):
                            setup_product = output
                    if setup_product and isinstance(asset_object, CharTask):
                        self._asset.get_task("Setup").inputs.add_input_from_product(setup_product)
                    if mod_product:
                        self._asset.get_task("Lookdev").inputs.add_input_from_product(mod_product)
                    textures_product = None
                    try:
                        surfacing = asset_object.get_task("Texturing")
                    except flow.MappedNameError:
                        pass
                    else:
                        for output in surfacing.outputs.mapped_items():
                            if isinstance(output, TexturesFolderProduct):
                                textures_product = output
                    if textures_product:
                        self._asset.get_task("Lookdev").inputs.add_input_from_product(textures_product)

        if not source_folder:
            source_folder = self.source_folder.get()
            if not source_folder:
                source_folder = self._assets.ingest.get_ingest_folder_for_asset(self._asset)
        else:
            self.source_folder.set(source_folder)

        if not os.path.isdir(source_folder):
            if asset_prod_id:
                prod_tracker.post_task_comment(
                    prod_id,
                    " <span style=\"color:#ef5566\">Cannot find source folder %s</span>"
                    % source_folder.replace('/', '\\'),
                    "Supervisor review",
                )
            logger.warning("%s is not a valid folder" % source_folder)
            return

        found_files = dict()
        textures_product = None
        setup_task = None
        setup_work = None
        setup_product = None
        baked_product = None
        lookdev_work = None
        assignment_file = None
        references = None
        copies_to_process = []
        ani_input = ''

        try:
            self._asset.tasks.change_type(BlenderLookdevTask.TYPENAME, BlenderLookdevTask)
            lookdev_task = self._asset.get_task(BlenderLookdevTask.TYPENAME)
        except (flow.MappedNameError, ValueError):
            lookdev_task = self._asset.add_task(BlenderLookdevTask.TYPENAME, BlenderLookdevTask)

        max_step = float(len(os.listdir(source_folder)) * 10)

        if not max_step:
            raise RuntimeError("This directory is not valid")

        i = 0
        coef = 70 / max_step

        for root, folders, files in os.walk(source_folder):
            root_basename = os.path.basename(root)
            step = i * 10
            if os.path.dirname(root) == source_folder:
                i = i + 1
                logger.info("Ingest %s\nprogress:%s" % (root_basename, step * coef))

            if root_basename.lower() in ("design", "rendu", "render"):
                references = self._ingest_design(root, files, found_files, lambda message, progress: logger.info(
                    "%s\nprogress:%s" % (message, (step + 10 * progress) * coef)
                )) or references
            elif root_basename == "surfacing":
                textures_product = self._ingest_surfacing()
            elif root_basename == "setup":
                setup_task, setup_work, setup_product, baked_product = self._ingest_setup(root, files, found_files,
                                                                                          lambda message,
                                                                                                 progress: logger.info(
                                                                                              "%s\nprogress:%s" % (
                                                                                              message, (
                                                                                                          step + 10 * progress) * coef))
                                                                                          )

            if 'surfacing' in root and textures_product:
                _result = self._ingest_surfacing_sub_folder(root, files, textures_product, found_files,
                                                            copies_to_process,
                                                            lambda message, progress: logger.info(
                                                                "%s\nprogress:%s" % (message, step * coef))
                                                            )
                if _result:
                    found_files[_result] = ["Referenced in Lookdev"]
                    assignment_file = _result

            if root not in found_files:
                for file in files:
                    file_path = os.path.join(root, file)
                    if file_path not in found_files:
                        found_files[file_path] = []

        step = 0
        max_step = len(copies_to_process)
        for source, destination in copies_to_process:
            step = step + 1
            logger.info("Copy %s\nprogress:%s" % (source, 70 + 20 * step / max_step))
            shutil.copyfile(source, destination)

        if textures_product:
            logger.info("Make Textures Product %s\nprogress:90" % textures_product.path())
            textures_product.folder.do_publish("Ingest from %r" % source_folder, True)
            if setup_task:
                setup_task.inputs.add_input_from_product(textures_product)
            lookdev_task.inputs.add_input_from_product(textures_product)

        assignment_maps = dict()
        if lookdev_task and assignment_file:
            assignment_maps, lookdev_dependencies = self.list_dependencies_from_assignment_file(assignment_file)
            for dependency in lookdev_dependencies:
                if isinstance(dependency, str):
                    lookdev_task.inputs.add_input_from_file(dependency)
                else:
                    lookdev_task.inputs.add_input_from_product(dependency)
            try:
                lookdev_task.inputs.add_input_from_file(assignment_file, priority=100, copy=True)
            except ValueError:
                pass

        if setup_work:
            logger.info("Make Setup and Lookdev Works %s\nprogress:92" % setup_work.path())

            baked_product.main_source.set(setup_work.file)
            setup_product.main_source.set(setup_work.file)
            input = lookdev_task.inputs.add_input_from_product(baked_product)
            input.namespace.set("%s_%s:MODEL" % (self._asset.ASSET_SHORT_TYPE, self._asset.name()))

            works = lookdev_task.works.mapped_items()
            for work in works:
                if isinstance(work, BlenderLookdevWork):
                    lookdev_work = work
                    break
            if not lookdev_work:
                lookdev_work = lookdev_task.works.add_work_from(input, BlenderLookdevWork)
                lookdev_work.main_source.set(input)

        if prod_id:
            logger.info("Update Kitsu\nprogress:95")
            handled_list = []
            for key, values in found_files.items():
                if values:
                    handled_files = "\n\t * " + "\n\t * ".join((os.path.basename(v) for v in values))
                    try:
                        rel_path = os.path.relpath(key, source_folder)
                    except ValueError:
                        rel_path = os.path.basename(source_folder)
                    handled_list.append(" * %s -> %s" % (rel_path, handled_files))
                else:
                    handled_list.append(
                        " * <span style=\"color:orange\">%s</span>" % os.path.relpath(key, source_folder))

            if not textures_product:
                handled_list.append(" * <span style=\"color:#ef5566\">Textures Not Found</span>")
            if not setup_task:
                handled_list.append(" * <span style=\"color:#ef5566\">Setup Not Found</span>")
            if not assignment_file:
                handled_list.append(" * <span style=\"color:#ef5566\">Assignment.json Not Found</span>")
            if not lookdev_task:
                handled_list.append(" * <span style=\"color:#ef5566\">Lookdev was not created</span>")
            if not references:
                handled_list.append(" * <span style=\"color:#ef5566\">References/Thumbnails not found</span>")

            if assignment_maps:
                handled_files = []
                for key, map in assignment_maps.items():
                    if ('/' in map or '\\' in map) and os.path.isfile(map):
                        if file_size(map) > 50:
                            handled_files.append("%s = %s" % (key, map))
                        else:
                            handled_files.append("<span style=\"color:orange\">%s = %s</span>" %
                                                 (key, map.replace('<', '').replace('>', '')))
                    else:
                        handled_files.append("<span style=\"color:#ef5566\">%s = %s</span>" %
                                             (key, map.replace('<', '').replace('>', '')))

                handled_files = sorted(handled_files, key=lambda x: x[2])

                handled_list.append('\n\n * Assignment json dependencies:')
                handled_files = "\n\t * " + "\n\t * ".join(handled_files)
                handled_list.append(handled_files)

            errors = []
            attachments = []
            for info in handled_list:
                if '#ef5566' in info:
                    errors.append(info)
            if errors:
                error_file = os.path.join(tempfile.gettempdir(), "%s_errors.md" % self._asset.name())
                with open(error_file, 'w') as fp:
                    fp.write('\n'.join(errors))

                attachments.append(error_file)

            prod_tracker.post_task_comment(
                prod_id,
                "Ingest processed with folder %s into %s\n\nfile handled:\n\n%s" % (
                    source_folder,
                    self._asset.path(),
                    '\n'.join(handled_list)
                ),
                "Supervisor review",
                attachments
            )

        self._asset.touch()
        if setup_work:
            if setup_task.status.get() in self.TO_HANDLE_STATUS:
                job = setup_work.initialize(force=True,
                                            do_publish=True,
                                            publish_message="Ingest from %s" % ani_input,
                                            do_validate=True)
                if wait_jobs:
                    job.wait()
                    if lookdev_task and lookdev_task.status.get() == "TODO":
                        time.sleep(10)
                        job = lookdev_work.initialize(force=True,
                                                      do_publish=True,
                                                      publish_message="Ingest from %s" % os.path.basename(
                                                          source_folder),
                                                      do_validate=False)
                        job.wait()
        logger.info("Ingest Ended\nprogress:100")
        logger.info("Ingest of %s Ended !" % asset_name)
