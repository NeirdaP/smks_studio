import os
import shutil

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksMap, SmksObject

from smks_studio.flow.muster import Muster

from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.task.tasks import Tasks, AddTask
from smks_studio.flow.common.product import Product

from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.file import Folder

from .shot import Shots
from .asset import Assets

from .admin import Admin


def register_work_files():
    from smks_studio.flow.common.task.product_task import ProductTask
    from ..work_files.blender.lookdev import BlenderLookdevWork
    from ..work_files.maya.setup import MayaSetupWork

    ProductTask.register_work_file_class(MayaSetupWork)
    ProductTask.register_work_file_class(BlenderLookdevWork)


def register_products():
    from smks_studio.flow.common.task.product_task import ProductTask
    from ..products.blender.surfacing import BlenderSurfacing
    from ..products.maya.actor_anim import MayaActorAnim
    from ..products.alembic.baked import AlembicBaked
    from ..products.images import TexturesFolderProduct

    ProductTask.register_product_file_class(BlenderSurfacing)
    ProductTask.register_product_file_class(MayaActorAnim)
    ProductTask.register_product_file_class(AlembicBaked)
    ProductTask.register_product_file_class(TexturesFolderProduct)


class Productions(Tasks):

    ICON = 'supa_prod'
    _project = flow.Parent()

    add_task = copy_child(Tasks.add_task).ui(label="Add Production")

    def available_task_types(self):
        from smks_studio.flow.supa_nexus.project.production import Production

        return {
            Production.TYPE: Production,
        }

    def available_user_names(self):
        return self._project.users.mapped_names()

    def get_user(self, name):
        return self._project.users.get_mapped(name)

    def path(self):
        return self._project.path()


class ProductsReferences(SmksMap):

    @classmethod
    def mapped_type(cls):
        return Product.ref_type()


class TexturesLib(Folder):

    files = flow.HashParam()

    def add_file(self, source_path, subfolder):
        destination_dir = os.path.join(self.path(), subfolder)
        try:
            os.makedirs(destination_dir)
        except OSError:
            pass
        basename = os.path.basename(source_path)
        destination = os.path.join(destination_dir, basename)
        shutil.copyfile(source_path, destination)
        self.files.set_key(os.path.relpath(destination, self.path()), source_path)
        return destination


class Library(SmksObject, FolderMixin):
    ICON = 'folder'
    textures_lib = flow.Child(TexturesLib)


class CommonResources(SmksObject, FolderMixin):

    ICON = 'bank'

    lookdev_render_set = flow.Child(BlenderScene)
    library = flow.Child(Library)

    def path_basename(self):
        return super(CommonResources, self).path_basename().upper()


class BurrowProject(SmksProject):

    products = flow.Child(ProductsReferences).ui(hidden=True)
    common_resources = flow.Child(CommonResources)
    assets = flow.Child(Assets).ui(show_filter=True, columns_width=(25, 20, 10, 20), default_height=400, auto_fit=False)
    shots = flow.Child(Shots).ui(show_filter=True, columns_width=(25, 20, 10, 20), default_height=400, auto_fit=False)

    with flow.group('Tech'):
        muster = flow.Child(Muster)
        admin = flow.Child(Admin)

    def __init__(self, parent, name):
        super(BurrowProject, self).__init__(parent, name)
        register_work_files()
        register_products()

    def production_tracker_client(self, auto_connect=True):
        production_tracker = self.admin.production_tracker.system
        if production_tracker.get() == production_tracker.AQUARIUM:
            client = self.admin.production_tracker.aquarium
        else:
            client = self.admin.production_tracker.kitsu
        if auto_connect and not client.is_connected():
            client.connect()
        return client

    def versioning_system(self):
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self.admin.versioning_system.versa_system
        return self.admin.versioning_system.reversion_system

    def get_work_path(self):
        return self.path_dirname()
