from ..dpa.file import File
from ..dpa.file.work_file import WorkFile, WorkFiles
from ..dpa.file.product import Product

from ..project.production import ProductionObject


class ProductionFile(File, ProductionObject):

    def root_path(self):
        return self.production().path()

    def local_root_path(self):
        return self.production().local_path()


class ProductionWorkFile(WorkFile, ProductionObject):

    def root_path(self):
        return self.production().path()

    def local_root_path(self):
        return self.production().local_path()


class ProductionWorkFiles(WorkFiles):

    @classmethod
    def mapped_type(cls):
        return ProductionWorkFile


class ProductionProduct(Product, ProductionObject):

    def root_path(self):
        return self.production().path()

    def local_root_path(self):
        return self.production().local_path()
