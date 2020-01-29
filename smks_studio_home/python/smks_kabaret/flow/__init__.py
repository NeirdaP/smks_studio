import logging

from kabaret import flow


class VirtualChild(flow.Child):

    @classmethod
    def type_relation_name(cls, name):
        return "_%s_TYPE_" % name.upper()

    @classmethod
    def override_child_type(cls, child, new_type):
        child_name = child.name()
        parent = child._mng.parent
        type_relation_name = VirtualChild.type_relation_name(child_name)
        try:
            type_name = parent._mng.get_existing_child(type_relation_name)
        except flow.MissingChildError:
            type_name = flow.values.StringValue(parent, type_relation_name)

        if issubclass(new_type, flow.Object):
            object_type = new_type
            new_type = new_type.__module__ + '.' + new_type.__name__
        else:
            object_type = parent._mng.qualified_type_name_to_type(type_name.get())

        relations = parent._mng.relations()
        relation = [rel for rel in relations if rel.name == child_name][0]
        if not issubclass(object_type, relation.related_type):
            raise RuntimeError("Cannot cast %s from %r into %r" % (child.oid(), relation.related_type, new_type))

        type_name.set(new_type)

        try:
            parent._mng.destroy_child(child_name)
        except flow.MissingChildError:
            pass

    def _create_object(self, parent):
        type_relation_name = self.type_relation_name(self.name)
        try:
            type_name = parent._mng.get_existing_child(type_relation_name)
        except flow.MissingChildError:
            type_name = flow.values.StringValue(parent, type_relation_name)

        try:
            object_type = parent._mng.qualified_type_name_to_type(type_name.get())
        except:
            object_type = self.related_type

        try:
            related = object_type(parent, self.name)
        except:
            logging.getLogger('kabaret.flow').error(
                'Creating related object: %s(%r, %r)' % (
                    object_type.__name__, parent.oid(), self.name
                )
            )
            raise
        return related
