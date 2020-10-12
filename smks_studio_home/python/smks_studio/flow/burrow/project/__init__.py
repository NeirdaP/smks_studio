import getpass

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksMap

from smks_studio.flow.muster import Muster

from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.task.tasks import Tasks, AddTask
from smks_studio.flow.common.product import Product

from .film import Films
from .asset import Assets

from .admin import Admin


def register_work_files():
    from smks_studio.flow.supa_nexus.dpa.task import ProductTask

    from smks_studio.flow.common.file import (
        maya, nuke, afterfx, photoshop, krita, blender
    )
    from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
    from ..work_files.blender.lookdev import BlenderLookDev
    from ..work_files.maya.setup import MayaSetup

    ProductTask.register_work_file_class(MayaSetup)
    ProductTask.register_work_file_class(BlenderLookDev)
    ProductTask.register_work_file_class(nuke.NukeScript)
    ProductTask.register_work_file_class(afterfx.AfterFXScript)
    ProductTask.register_work_file_class(photoshop.PhotoshopDocument)
    ProductTask.register_work_file_class(krita.KritaDocument)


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


class BurrowProject(SmksProject):

    products = flow.Child(ProductsReferences)
    assets = flow.Child(Assets).ui(show_filter=True, columns_width=(20, 20, 10, 20), default_height=400, auto_fit=False)
    films = flow.Child(Films).ui(show_filter=True, columns_width=(20, 20, 10, 20), default_height=400, auto_fit=False)

    with flow.group('Tech'):
        muster = flow.Child(Muster)
        admin = flow.Child(Admin)

    def __init__(self, parent, name):
        super(BurrowProject, self).__init__(parent, name)
        register_work_files()

    def production_tracker_client(self):
        production_tracker = self.admin.production_tracker.system
        if production_tracker.get() == production_tracker.AQUARIUM:
            client = self.admin.production_tracker.aquarium
        else:
            client = self.admin.production_tracker.kitsu
        if not client.is_connected():
            client.connect()
        return client

    def versioning_system(self):
        system_choice = self.admin.versioning_system.system
        if system_choice.get() == system_choice.VERSA:
            return self.admin.versioning_system.versa_system
        return self.admin.versioning_system.reversion_system

    def get_work_path(self):
        return self.path_dirname()
