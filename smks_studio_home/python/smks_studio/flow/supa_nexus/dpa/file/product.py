from kabaret import flow

from smks_studio.flow.common.file.file import File


class Bank(flow.Map):

    @classmethod
    def mapped_type(cls):
        return ProductRef

    def columns(self):
        return ["Name", "File", "Type"]

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Name=item.name(),
            File=item.filename(),
            Type=item.__class__.__name__
        ))


class ProductRef(flow.Object):

    product = flow.Connection(File)
