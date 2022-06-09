# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging

import six

from kabaret import flow
from smks_kabaret.flow.utils import EditMonkeyPatch
from smks_kabaret.flow.object import SmksObjectType, SmksDocumented, SmksObject
from smks_kabaret.flow.action import SmksAction
from smks_kabaret.values.set_value import SetValue, MultiSetValue


class AddItemAction(flow.Action):

    _map = flow.Parent()

    new_name = flow.Param()

    ICON = "add"
    CANCEL, OK = 'Cancel', 'Ok'

    def _fill_ui(self, ui):
        from smks_studio.utils.python.string import titlelized

        super(AddItemAction, self)._fill_ui(ui)
        ui["label"] = "Add New %s" % titlelized(self._map.mapped_type().__name__)

    def allow_context(self, context):
        return self._map.allow_default_add_action()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.new_name.get())
        self._map.touch()


class SmksMap(six.with_metaclass(SmksObjectType, flow.Map, SmksDocumented)):
    USER_RESTRICTION = None

    add_action = flow.Child(AddItemAction)  # type: AddItemAction
    _tasks_per_tags = flow.Param([], MultiSetValue)  # type: MultiSetValue

    with flow.group("Tech"):
        monkey_patch = flow.Child(EditMonkeyPatch).ui(label="Monkey Patch...")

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

    def _item_cmp(self, name1, name2):
        return name1.__cmp__(name2)

    def allow_default_add_action(self):
        return False

    def unit_test(self):
        raise NotImplementedError()

    def _destroy(self):
        self.clear()
        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
            child = getattr(self, rel.name)
            if isinstance(child, SmksObject) or isinstance(child, SmksAction) or isinstance(child, SmksMap):
                child._destroy()
            elif isinstance(child, flow.values.Value):
                child._mng.value_store._db.delete(child._mng.value_store._key(child.oid()))

    def remove(self, name):
        object = self.get_mapped(name)
        try:
            object._destroy()
        except AttributeError:
            pass
        super(SmksMap, self).remove(name)

    def clear(self):
        '''
        Remove all Objects from the Map.
        '''
        items = self.mapped_items()

        self._mapped_names.revert_to_default()
        self._mapped_types.set({})

        for item in items:
            if isinstance(item, SmksObject) or isinstance(item, SmksAction) or isinstance(item, SmksMap):
                item._destroy()
            try:
                self._mng.destroy_child(item.name())
            except flow.MissingChildError:
                pass

    def _filter_item(self, item_name, filters, extra_filters):
        """
        return the corresponding item if it match to the filters, else return None
        :param item_name:
        :param (list) filters: list of string filtering the name
        :param (dict) extra_filters: extra dict defined by rows_extra_filters method
        :return:
        """
        return self.get_mapped(item_name)

    def _filter_names(self, names, filters, extra_filters):
        has_tag = False
        _tags = self._tasks_per_tags.set_names()

        _tagged_names = set(names)
        for f in filters:
            if f in _tags:
                has_tag = True
                _tagged_names = _tagged_names.intersection(self._tasks_per_tags.get_set_members(f))

        if not has_tag:
            _tagged_names = set()

        if not filters or '*' in filters:
            filtered_names = names
        else:
            name_filers = [f for f in filters if ':' not in f]
            filtered_names = set(filter(lambda x: all(f in x.lower() for f in name_filers), names))

        result = []
        # reiterate names to keep original order
        for name in names:
            if name in _tagged_names or name in filtered_names:
                result.append(name)

        return result

    def rows_extra_filters(self):
        """
        Define filters according to some custom Param
        """
        return dict()

    def rows(self, filter='', page_size=None):
        page_num = self.current_page_num()
        page_size = page_size or self.page_size()
        filters = str(filter).lower().split(' ')
        extra_filters = self.rows_extra_filters()
        map_length = len(self)
        count = 0

        if '*' in filters:
            page_size = None

        i = 0

        if page_size:
            while count < page_size:
                if page_num * page_size > map_length:
                    return
                for name in self._filter_names(self.mapped_names(page_num, page_size),
                                               filters, extra_filters):
                    item = self._filter_item(name, filters, extra_filters)
                    if item:
                        yield self.row(item)
                        count += 1
                    elif i % 5 == 0:
                        yield '', None
                    i += 1
                page_num += 1
        else:
            for name in self._filter_names(self.mapped_names(page_num, page_size),
                                           filters, extra_filters):
                item = self._filter_item(name, filters, extra_filters)
                if item:
                    yield self.row(item)
                elif i % 5 == 0:
                    yield '', None
                i += 1

    def change_type(self, mapped_name, object_type):
        mapped_names = []
        if mapped_name:
            mapped_name = mapped_name.replace(' ', '_')
            if not self._mapped_types.has_key(mapped_name):
                raise ValueError("Cannot find %r in %r" % (mapped_name, self.oid()))
            mapped_names = [mapped_name]
        else:
            mapped_names = self.mapped_names()
        qualified_type_name = self._mng.get_qualified_type_name(object_type) if object_type else ''
        for name in mapped_names:
            if name in self._mng.children:
                del self._mng.children[name]
            if self._mapped_types.get_key(name) != qualified_type_name:
                self._mapped_types.set_key(name, qualified_type_name)

    def get_mapped_type(self, mapped_name):
        return self._mng.qualified_type_name_to_type(self._mapped_types.get_key(mapped_name.replace(' ', '_')))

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

    def get_mapped(self, name):
        return super(SmksMap, self).get_mapped(name.replace(' ', '_'))

    def has_mapped_name(self, name):
        return super(SmksMap, self).has_mapped_name(name.replace(' ', '_'))

    def add(self, name, object_type=None):
        return super(SmksMap, self).add(name.replace(' ', '_'), object_type)

    def set_mapped_score(self, name, score):
        self._mapped_names.set_score(name.replace(' ', '_'), score)

    def mapped_names(self, page_num=0, page_size=None):
        if page_size is not None:
            first = (page_num * page_size)
            last = first + page_size - 1
            return self._mapped_names.get_range(first, last)
        return self._mapped_names.get()

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType

        ui['icon'] = self.ICON
        if self.USER_RESTRICTION and not ui.get("hidden"):
            try:
                current_user = self.root().session().cmds.Flow.current_user()
            except AttributeError:
                return False
            ui["hidden"] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(self.USER_RESTRICTION)

    def register_item_tags(self, item, tags):
        """
        register new tags which allow to find item
        """
        for tag in tags:
            self._tasks_per_tags.add_set_member(tag.lower(), item.name())

    def unregister_item_tags(self, item, tags):
        """
        remove registered tags for item
        """
        for tag in tags:
            self._tasks_per_tags.remove_set_member(tag.lower(), item.name())

    def available_tags(self):
        return self._tasks_per_tags.set_names()


class SmksDynamicMap(six.with_metaclass(SmksObjectType, flow.DynamicMap, SmksDocumented)):

    def _filter_item(self, item_name, filters, extra_filters):
        """
        return the corresponding item if it match to the filters, else return None
        :param item_name:
        :param (list) filters: list of string filtering the name
        :param (dict) extra_filters: extra dict defined by rows_extra_filters method
        :return:
        """
        return self.get_mapped(item_name)

    def _filter_names(self, names, filters, extra_filters):
        if not filters or '*' in filters:
            return names
        name_filers = [f for f in filters if ':' not in f]
        return filter(lambda x: all(f in x.lower() for f in name_filers), names)

    def rows_extra_filters(self):
        return dict()

    def rows(self, filter='', page_size=None):
        page_num = self.current_page_num()
        page_size = page_size or self.page_size()
        filters = str(filter).lower().split(' ')
        extra_filters = self.rows_extra_filters()
        map_length = len(self)
        count = 0

        if '*' in filters:
            page_size = None

        if page_size:
            while count < page_size:
                if page_num * page_size > map_length:
                    return
                for name in self._filter_names(self.mapped_names(page_num, page_size), filters, extra_filters):
                    item = self._filter_item(name, filters, extra_filters)
                    if item:
                        yield self.row(item)
                        count += 1
                page_num += 1
        else:
            for name in self._filter_names(self.mapped_names(page_num, page_size), filters, extra_filters):
                item = self._filter_item(name, filters, extra_filters)
                if item:
                    yield self.row(item)

    def unit_test(self):
        raise NotImplementedError()

