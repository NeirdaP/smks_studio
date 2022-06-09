# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging

import six

from kabaret import flow

from .utils import indexed_relation, EditMonkeyPatch, HelpAction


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
                    rel.__doc__ = '{}\n:py:class:`{}.{}`'.format(rel.__doc__ or "",
                                                     rel.related_type.__module__,
                                                     rel.related_type.__name__)
                except AttributeError:
                    pass

        class_dict["__doc__"] = class_dict.get("__doc__", '') + "\n".join(relations_doc) + '\n'

        instance = super(SmksObjectType, cls).__new__(cls, class_name, bases, class_dict)
        return instance


class SmksDocumented(six.with_metaclass(flow.object.ObjectType, object)):
    HELP_LINK = None

    help__ = flow.Child(HelpAction).ui(label="Help")

    def __init__(self, *args, **kwargs):
        super(SmksDocumented, self).__init__(*args, **kwargs)


class SmksObject(six.with_metaclass(SmksObjectType, flow.Object, SmksDocumented)):
    """
    Override of flow.Object which contain Help and Monkey patch actions
    """
    USER_RESTRICTION = None

    with flow.group("Tech"):
        monkey_patch = indexed_relation(flow.Child(EditMonkeyPatch), 50).ui(label="Monkey Patch...")

    help__ = indexed_relation(flow.Child(HelpAction), 1).ui(label="Help", hidden=True)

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

    def add_new_relation(self, relation_type, relation_name, *relation_args, **relation_kwargs):
        new_relation = relation_type(*relation_args, **relation_kwargs)
        new_relation.name = relation_name
        setattr(self.__class__, relation_name, new_relation)
        self._relations.append(new_relation)

    def _destroy(self):
        from .map import SmksMap
        from .action import SmksAction

        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
            child = getattr(self, rel.name)
            if isinstance(child, (SmksObject, SmksAction, SmksMap)):
                child._destroy()
            elif isinstance(child, flow.values.Value):
                child._mng.value_store._db.delete(child._mng.value_store._key(child.oid()))

    def __repr__(self):
        return "%s <%s>" % (self.__class__.__name__, self.name())

    def __hash__(self):
        """
        Process a unique id from oid (Object ID)
        """
        import hashlib
        hash_object = hashlib.md5(self.oid().encode())
        return int(hash_object.hexdigest(), 16)

    def hex_hash(self):
        """
        Process a unique id from oid (Object ID) as string
        """
        import hashlib
        hash_object = hashlib.md5(self.oid().encode())
        return hash_object.hexdigest()

    def unit_test(self):
        """
        Should be implemented in subclasses to check the efficiency of the object
        """
        raise NotImplementedError()

    def add_relation(self, name, relation):
        """
        Add a new relation
        """
        relation = relation
        relation.name = name
        self._relations = self._relations.copy()
        self._relations.append(relation)
        setattr(self, name, relation._create_object(self))

    def set_relation(self, name, new_relation):
        """
        Override an existing relation
        """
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
        """
        Override an existing method
        """
        import types
        setattr(self, name, types.MethodType(function, self))

    def get_report(self):
        """
        Function used for InGrid formatting
        """
        return self.summary()

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType

        ui['icon'] = self.ICON
        if self.USER_RESTRICTION and not ui.get("hidden"):
            try:
                current_user = self.root().session().cmds.Flow.current_user()
            except AttributeError:
                return False
            ui["hidden"] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(self.USER_RESTRICTION)

    def filter_presets(self):
        """
        :return: list of predefined filters
        :rtype: list[str]
        """
        return []