from kabaret import flow

from .product import ProductRef


class Input(flow.Object):
    product = flow.Child(ProductRef)
    version = flow.Param('HEAD')
    dirty = flow.Param(False).ui(editor='bool', editable=False)
    local = flow.Param(False).ui(editor='bool')

    def path(self):
        return self.product.get().path()

    def prepare(self):
        pass

    def install(self):
        pass
