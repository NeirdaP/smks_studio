import os

from kabaret import flow

from smks_studio.flow.common import file


def indexed(base_class, rel, index):
    rel.index = index - len(base_class._relations)
    return rel


class File(file.File):

    TYPE = 'Text'

    _parent = flow.Parent()

    file_path = indexed(file.File, flow.Computed(), 0)
    filename = indexed(file.File, flow.Param(''), 0).ui(hidden=True)

    def __init__(self, parent, name):
        super(File, self).__init__(parent, name)
        self._production_root = None

    def compute_child_value(self, child_value):
        if child_value is self.file_path:
            self.file_path.set(self.working_path())
        else:
            super(File, self).compute_child_value(child_value)

    def directory(self):
        if os.path.isabs(self.filename.get()):
            return os.path.dirname(self.filename.get())
        path = file.find_path(self._parent)
        if path:
            return path
        return os.path.expanduser("~")

    def path(self):
        if os.path.isabs(self.filename.get()):
            path = self.filename.get()
        else:
            path = os.path.join(self.directory(), self.filename.get())
        if not path.endswith(self.extension()):
            return path + self.extension()
        return path

    @classmethod
    def extension(cls):
        return '.txt'
