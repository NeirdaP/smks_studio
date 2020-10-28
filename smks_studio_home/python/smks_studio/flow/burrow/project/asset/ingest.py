# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.product import Products, FolderProduct

from .asset_task import AssetProductTask
from .lookdev import LookdevTask


class IngestFolderProduct(FolderProduct):
    FAMILY = 'Ingest'


class IngestAction(SmksAction):
    _task = flow.Parent()
    source_folder = flow.Param("").ui(editor="path", mode="d")

    DEFAULT_MESSAGE = "Update Asset from receptions"
    OK = 'Ingest'

    def run(self, button):
        if button is self.CANCEL:
            return
        if not os.path.isdir(self.source_folder.get()):
            self.set_error_message("%s is not a valid folder" % self.source_folder.get())
            return self.get_result(close=False)
        return self._task.ingest(self.source_folder.get())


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
    TYPE = 'Ingest'

    _asset = flow.Parent(2)

    source_folder = flow.Param("").ui(editable=False)
    ingest_folder = flow.Child(IngestAction)

    inputs = copy_child(AssetProductTask.inputs).ui(hidden=True)
    works = copy_child(AssetProductTask.works).ui(hidden=True)
    outputs = flow.Child(IngestOutputs).ui(hidden=True)

    def available_product_types(self):
        return [IngestFolderProduct]

    def ingest(self, source_folder=''):
        import shutil

        from smks_studio.utils.file import is_image

        from smks_studio.flow.burrow.work_files.maya.setup import MayaSetupWork
        from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic
        from smks_studio.flow.burrow.products.maya import MayaProduct
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct

        if not source_folder:
            source_folder = self.source_folder.get()
        else:
            self.source_folder.set(source_folder)

        handled = dict()
        textures_product = None
        setup_task = None
        setup_work = None
        setup_product = None
        baked_product = None
        lookdev_work = None
        ani_input = ''

        try:
            lookdev_task = self._asset.get_task("Lookdev")
        except flow.MappedNameError:
            lookdev_task = self._asset.add_task("Lookdev", LookdevTask)

        for root, folders, files in os.walk(source_folder):
            root_basename = os.path.basename(root)
            if root_basename == "design":
                try:
                    reference_task = self._asset.get_task("Reference")
                except flow.MappedNameError:
                    pass
                else:
                    references = []
                    for file in files:
                        if is_image(file):
                            file_path = os.path.join(root, file)

                            try:
                                references.append(file_path)
                            except ValueError:
                                pass
                            else:
                                handled[file_path] = ["Update Kitsu"]
                    if references:
                        reference_task.references.add_references_from_file(references, True, True)
            elif root_basename == "surfacing":
                try:
                    surfacing_task = self._asset.get_task("Surfacing")
                except flow.MappedNameError:
                    pass
                else:
                    products = surfacing_task.outputs.mapped_items()
                    for product in products:
                        if isinstance(product, TexturesFolderProduct):
                            textures_product = product
                            break

                    if not textures_product:
                        textures_product = surfacing_task.outputs.add('', TexturesFolderProduct)
                    textures_product.folder.create_new_version('', False)
            elif root_basename == "setup":
                try:
                    setup_task = self._asset.get_task("Setup")
                except flow.MappedNameError:
                    pass
                else:
                    ani_uv = ''
                    ani = ''
                    for file in files:
                        file_basename = file[:-3]
                        if file_basename.endswith("ANI_uv"):
                            ani_uv = os.path.join(root, file)
                            break
                        elif file_basename.endswith("ANI"):
                            ani = os.path.join(root, file)
                    ani_input = ani_uv or ani
                    if ani_input:
                        handled[ani_input] = []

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

                        handled[ani_input].append(setup_work.file.path())
                        handled[ani_input].append(setup_product.file.path())
                        handled[ani_input].append(baked_product.file.path())

            if 'surfacing' in root and textures_product:
                handled[root] = []
                for file in files:
                    file_path = os.path.join(root, file)
                    if is_image(file):
                        if file.rsplit('.', 1)[-1] in ('png', 'jpg', 'jpeg'):
                            quality_folder = TexturesFolderProduct.LOW_DIR
                        else:
                            quality_folder = TexturesFolderProduct.HIGH_DIR
                        texture_path = textures_product.add_texture(os.path.basename(file), quality_folder)
                        shutil.copyfile(file_path, texture_path)
                        handled[root].append(texture_path)
                if not handled[root]:
                    del handled[root]

        if textures_product:
            textures_product.folder.do_publish("Ingest from %r" % source_folder, True)
            if setup_work:
                setup_task.inputs.add_input_from_product(textures_product)
            lookdev_task.inputs.add_input_from_product(textures_product)
        if setup_work:
            baked_product.main_source.set(setup_work.file)
            setup_product.main_source.set(setup_work.file)
            input = lookdev_task.inputs.add_input_from_product(baked_product)

            works = lookdev_task.works.mapped_items()
            for work in works:
                if isinstance(work, BlenderLookdevWork):
                    lookdev_work = work
                    break
            if not lookdev_work:
                lookdev_work = lookdev_task.works.add_work_from(input, BlenderLookdevWork)

            setup_work.initialize(do_publish=True, publish_message="Ingest from %s" % ani_input, do_validate=True)

        prod_id = self._prod_tracker_id.get()
        if prod_id:
            prod_tracker = self.root().project().production_tracker_client()
            handled_list = []
            for key, values in handled.items():
                handled_files = "\n\t * " + "\n\t * ".join((os.path.basename(v) for v in values))
                handled_list.append(" * %s -> %s" % (os.path.relpath(key, source_folder), handled_files))
            prod_tracker.post_task_comment(
                prod_id,
                "Ingest processed with folder %s into %s\n\nfile handled:\n\n%s" % (
                        source_folder,
                        self._asset.path(),
                        '\n'.join(handled_list)
                ),
                "Supervisor review"
            )
        self._asset.touch()
