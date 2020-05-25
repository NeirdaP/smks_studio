from kabaret import flow


class MonkeyOverride(flow.Object):
    overridden_class = flow.Param("").ui(editable=False)
    code = flow.Param("").ui(editor="textarea")


class MonkeyOverrides(flow.Map):

    @classmethod
    def mapped_type(cls):
        return MonkeyOverride

    @classmethod
    def get_key_from_class(cls, class_type):
        import hashlib
        name = class_type.__module__ + '.' + class_type.__name__
        m = hashlib.sha1()
        m.update(name.encode('ascii'))
        return 'O' + m.hexdigest()[:16]

    def add_override(self, class_type):
        override = self.add(self.get_key_from_class(class_type))
        override.overridden_class.set(class_type.__module__ + '.' + class_type.__name__)
        return override

    def get_override(self, class_type):
        key = self.get_key_from_class(class_type)
        if not self.has_mapped_name(key):
            return None
        return self.get_mapped(key)

    def columns(self):
        return ["Class"]

    def _fill_row_cells(self, row, item):
        row["Class"] = item.overridden_class.get()


class MonkeyPatch(flow.Object):
    ICON = 'monkey_patch'
    overrides = flow.Child(MonkeyOverrides)
