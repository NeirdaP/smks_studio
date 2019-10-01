from kabaret import flow

from . import File


class Bank(flow.Map):

    @classmethod
    def mapped_type(cls):
        return Product

    def columns(self):
        return ["Name", "File", "Type"]

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Name=item.name(),
            File=item.filename(),
            Type=item.__class__.__name__
        ))


class Product(File):
    pass


class ProductRef(flow.Object):

    product = flow.Connection(Product)
