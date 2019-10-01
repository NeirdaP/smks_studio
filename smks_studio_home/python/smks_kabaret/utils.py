from kabaret import flow


def copy_child(relation):
    return flow.Child(relation.related_type).ui(**relation._ui)


def find_attr_in_parents(start_object, attribute_name):
    parent = start_object._mng.parent
    while parent:
        try:
            return getattr(parent, attribute_name)
        except AttributeError:
            parent = parent._mng.parent
    return None


def inherited(method):
    def inherited_method(*args, **kwargs):
        self = args[0]
        parent = self._mng.parent
        while parent:
            try:
                parent_method = getattr(parent, method.__name__)
            except AttributeError:
                parent = parent._mng.parent
            else:
                return parent_method(*args[1:], **kwargs)
        return method(*args, **kwargs)
    return inherited_method
