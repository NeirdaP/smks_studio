# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging

from kabaret import flow


def _smks_ref(ref_type):

    class SmksRef(flow.values.Ref):

        def __init__(self, parent, name):
            super(SmksRef, self).__init__(parent, name)
            self._ref_type = ref_type

        def get(self):
            source_oid = self.get_source_oid()
            if self.source_object is None or self.source_object.oid() != source_oid:
                if source_oid is None:
                    return None
                project_name = source_oid.split('/', 2)[1]
                project = self.root().project()
                if project.name() == project_name:
                    root = self
                else:
                    # Cross Project reference
                    root = self.root().session().get_actor('Flow').get_project_root(project_name)
                try:
                    self.source_object = root._mng.get_object(source_oid)
                except (flow.MissingChildError, flow.MissingRelationError):
                    logging.getLogger("kabaret.smks_studio.flow").warning("The reference %s does not exist anymore" %
                                                                          source_oid)
                    self.set(None)

            return self.source_object

        def _assert_source_compatible(self, object):
            return True

        def _validate_source_object(self, source_object):
            if source_object is not None:
                if self._ref_type is not None and not isinstance(source_object, self._ref_type):
                    raise flow.RefSourceTypeError('This is not a %s' % self._ref_type.__name__)
            return source_object

    return SmksRef


class VirtualChild(flow.Child):
    """
    Child of which related_type can be overridden anytime
    """

    @classmethod
    def type_relation_name(cls, name):
        return "_%s_TYPE_" % name.upper()

    @classmethod
    def override_child_type(cls, child, new_type):
        """
        This function change the related_type of a VirtualChild
        Example usage:: `VirtualChild.override_child_type(self.my_virtual_child, CustomObject)`
        """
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
            if 'flow.organ.action.' in new_type:  # workaround for kabaret refactor transition
                new_type.replace('flow.organ.action.', 'flow.common.action.')
        else:
            object_type = parent._mng.qualified_type_name_to_type(type_name.get())

        if new_type == type_name.get():
            return

        relations = parent._mng.relations()
        relation = [rel for rel in relations if rel.name == child_name][0]
        if relation.related_type:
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


class SmksConnection(flow.Connection):

    def __init__(self, related_type=None, ref_type=None):
        super(SmksConnection, self).__init__(ref_type=ref_type or _smks_ref(related_type))


class SmksRelative(flow.Relative):
    """
    Override of flow.Relative which asks parent for the object to reference
    Implements get_child_relative_oid in parent to make this relation works
    get_child_relative_oid should take this relation as parameter and
    should return the oid of the referenced object (this oid can be relative to itself)

>>>class MyFlowObject(flow.Object):
>>>     child = flow.Child(CustomObject)
>>>     mirror = SmksRelative()
>>>
>>>     def get_child_relative_oid(self, relation):
>>>         if relation is MyFlowObject.mirror:
>>>             # be sure to use correctly class attributes cause it refer to the Relation
>>>             return self.child.real_action.oid()
    """
    _cache_dict = dict()

    def __init__(self, cached=True, default_type=flow.Object):
        """
        :param cached: if True, store once the relative oid and will not recompute the
        get_child_relative_oid from parent
        """
        super(SmksRelative, self).__init__(None)
        self._cached = cached
        self.related_type = default_type

    def get_relative_oid(self, owner):
        oid = '{}/{}'.format(owner.oid(), self.name)
        if oid in self._cache_dict and self._cached:
            return self._cache_dict[oid]

        if not hasattr(owner, "get_child_relative_oid") \
                or not callable(owner.get_child_relative_oid):
            raise NotImplementedError("Please implements get_child_relative_oid in {}\n"
                                      "def get_child_relative_oid(self, relation): -> str".format(owner))
        self._relative_oid = owner.get_child_relative_oid(self)

        if self._cached:
            self._cache_dict[oid] = self._relative_oid
        return self._relative_oid

    def get_ui(self, of=None):
        ui = dict()
        if of is not None:
            related = self.__get__(of)
            if related:
                if not ui.get('icon'):
                    ui['icon'] = related.ICON
                related._fill_ui(ui)
        for key, value in self._ui.items():
            if value:
                ui[key] = value
        return ui