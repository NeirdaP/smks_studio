from kabaret import flow


class MapOfRefs(flow.Map):

    @classmethod
    def mapped_type(cls):
        return flow.values.Ref

    @classmethod
    def ref_target_type(cls):
        return flow.values.Ref

    def key_from_object(self, flow_object):
        import hashlib
        m = hashlib.sha1()
        m.update(flow_object.oid().replace('/', ''))
        return 'K' + m.hexdigest()[:16]

    def row(self, item):
        _oid, row = super(MapOfRefs, self).row(item)
        return item.get().oid(), row

    def add_ref(self, flow_object):
        if not isinstance(flow_object, self.ref_target_type()):
            raise RuntimeError("Cannot add %s to %s. Type does not correspond" % (flow_object.name(), self.name()))
        entry_name = self.key_from_object(flow_object)
        ref = self.add(entry_name, flow.values.Ref)
        ref.set(flow_object)

    def remove_ref(self, flow_object):
        entry_name = self.key_from_object(flow_object)
        self.remove(entry_name)
