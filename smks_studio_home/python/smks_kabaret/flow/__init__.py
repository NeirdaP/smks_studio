import logging
import six
import os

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


def indexed_relation(relation, index):
    relation.index = index
    return relation


class HelpAction(flow.Action):
    ICON = 'help'

    _parent = flow.Parent()

    def allow_context(self, context):
        try:
            return self._parent.HELP_LINK is not None
        except AttributeError:
            return False

    def needs_dialog(self):
        return False

    def run(self, button):
        os.startfile(self._parent.HELP_LINK)


class SmksObjectType(flow.object.ObjectType):

    def __new__(cls, class_name, bases, class_dict):
        relations = []
        for base in bases:
            try:
                base_relations = base._relations
            except AttributeError:
                pass
            else:
                relations.extend(base_relations)

        relation_index = len(relations)
        relations_doc = ['\n:Relation:']
        relations_by_type = dict()

        for name, o in class_dict.items():
            if isinstance(o, flow.relations._Relation):
                if not o.index:
                    o.index = relation_index
                relation_index += 1

                if name.startswith('_'):
                    continue

                type = o.__class__.__name__
                if type not in relations_by_type:
                    relations_by_type[type] = []
                o.name = name
                relations_by_type[type].append(o)

        for type, rels in relations_by_type.items():
            relations_doc.append("\n- %s" % type)
            for rel in rels:
                try:
                    relations_doc.append("\t- %s: :py:class:`%s.%s`" %
                                         (rel.name, rel.related_type.__module__, rel.related_type.__name__))
                except AttributeError:
                    relations_doc.append("\t- %s" % rel.name)

        class_dict["__doc__"] = class_dict.get("__doc__", '') + "\n".join(relations_doc) + '\n'

        instance = super(SmksObjectType, cls).__new__(cls, class_name, bases, class_dict)
        return instance


class SmksDocumented(six.with_metaclass(flow.object.ObjectType, object)):
    HELP_LINK = None

    with flow.group("Documentation"):
        help__ = indexed_relation(flow.Child(HelpAction), 70).ui(hidden=True, label="Help")

    def __init__(self, *args, **kwargs):
        super(SmksDocumented, self).__init__(*args, **kwargs)


class EditMonkeyPatch(flow.Action):
    ICON = 'monkey_patch'
    object = flow.Parent()

    code = flow.Param("").ui(editor="textarea")

    CANCEL, OK = "Cancel", "Patch !"

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.TD)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        patch = self.root().project().get_object_monkey_patch(self.object)
        self.code.set(patch)
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        try:
            _locals = locals()
            _locals["self"] = self.object
            six.exec_(self.code.get(), globals(), _locals)
        except Exception as e:
            import traceback
            logging.getLogger("kabaret.smks_kabaret").error(traceback.format_exc())
            return self.get_result(close=False)
        else:
            self.root().project().set_object_monkey_patch(self.object, self.code.get())


class SmksObject(six.with_metaclass(SmksObjectType, flow.Object, SmksDocumented)):

    monkey_patch = flow.Child(EditMonkeyPatch)

    def __init__(self, parent, name):
        super(SmksObject, self).__init__(parent, name)
        try:
            monkey_override = self.root().project().get_object_monkey_patch(self)
        except Exception as e:
            pass
        else:
            if monkey_override:
                locals_dict = locals()
                locals_dict['self'] = self
                try:
                    six.exec_(monkey_override, globals(), locals_dict)
                except Exception:
                    import traceback
                    traceback.print_exc()

    def unit_test(self):
        raise NotImplementedError()

    def add_relation(self, name, relation):
        relation = relation
        relation.name = name
        self._relations = self._relations.copy()
        self._relations.append(relation)
        setattr(self, name, relation._create_object(self))

    def set_relation(self, name, new_relation):
        new_relation.name = name
        try:
            del self._mng.children[name]
        except:
            pass
        _new_relations = []
        added = False
        for relation in self._relations:
            if relation.name == name:
                _new_relations.append(new_relation)
                added = True
            else:
                _new_relations.append(relation)
        if not added:
            _new_relations.append(new_relation)
        self._relations = _new_relations
        setattr(self, name, new_relation._create_object(self))

    def set_method(self, name, function):
        import types
        setattr(self, name, types.MethodType(function, self))

    def get_report(self):
        return self.summary()


class SmksAction(six.with_metaclass(SmksObjectType, flow.Action, SmksDocumented)):

    CANCEL, OK = 'Cancel', 'Run'

    def unit_test(self):
        raise NotImplementedError()

    def get_buttons(self):
        return [self.CANCEL, self.OK]


class SmksMap(six.with_metaclass(SmksObjectType, flow.Map, SmksDocumented)):

    monkey_patch = flow.Child(EditMonkeyPatch)

    def __init__(self, parent, name):
        super(SmksMap, self).__init__(parent, name)
        try:
            monkey_override = self.root().project().get_object_monkey_patch(self)
        except Exception as e:
            pass
        else:
            if monkey_override:
                locals_dict = locals()
                locals_dict['self'] = self
                try:
                    six.exec_(monkey_override, globals(), locals_dict)
                except Exception:
                    import traceback
                    traceback.print_exc()

    def unit_test(self):
        raise NotImplementedError()

    def change_type(self, mapped_name, object_type):
        mapped_names = []
        if mapped_name:
            if not self._mapped_types.has_key(mapped_name):
                raise ValueError("Cannot find %r in %r" % (mapped_name, self.oid()))
            mapped_names = [mapped_name]
        else:
            mapped_names = self.mapped_names()
        qualified_type_name = self._mng.get_qualified_type_name(object_type) if object_type else ''
        for name in mapped_names:
            if name in self._mng.children:
                del self._mng.children[name]
            self._mapped_types.set_key(name, qualified_type_name)
            
    def get_mapped_type(self, mapped_name):
        return self._mng.qualified_type_name_to_type(self._mapped_types.get_key(mapped_name))
    
    def _get_mapped_item_type(self, mapped_name):
        object_qualified_type_name = self._mapped_types.get_key(mapped_name)
        if not object_qualified_type_name:
            return self.mapped_type()
        return super(SmksMap, self)._get_mapped_item_type(mapped_name)

    def add_relation(self, name, relation):
        relation.name = name
        self._relations = self._relations[:]  # cannot use list.copy before 3.3
        self._relations.append(relation)
        setattr(self, name, relation._create_object(self))

    def set_relation(self, name, new_relation):
        new_relation.name = name
        try:
            del self._mng.children[name]
        except:
            pass
        _new_relations = []
        added = False
        for relation in self._relations:
            if relation.name == name:
                _new_relations.append(new_relation)
                added = True
            else:
                _new_relations.append(relation)
        if not added:
            _new_relations.append(new_relation)
        self._relations = _new_relations
        setattr(self, name, new_relation._create_object(self))


class SmksDynamicMap(six.with_metaclass(SmksObjectType, flow.DynamicMap, SmksDocumented)):

    def unit_test(self):
        raise NotImplementedError()
