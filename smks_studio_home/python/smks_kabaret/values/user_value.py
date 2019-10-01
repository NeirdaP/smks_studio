import getpass

from kabaret.flow.values import HashValue
from kabaret.flow.map import Map

from kabaret import flow


class UserValue(HashValue):

    DEFAULT_EDITOR = None

    def set(self, value):
        self.set_key(getpass.getuser(), value)

    def get(self):
        if not self.has_key(getpass.getuser()):
            self.set(self._default_value)
        return self.get_key(getpass.getuser())


class MorphMap(Map):

    mirror = flow.Parent()

    def _get_mapped_item_type(self, mapped_name):
        '''
        Returns the type of the given mapped item.
        NB: The GUI assumes that the returned type is a subclass
        of mapped_type().

        '''
        object_qualified_type_name = self._mapped_types.get_key(mapped_name)
        try:
            object_type = self._mng.qualified_type_name_to_type(
                object_qualified_type_name
            )
        except ImportError:
            mapped_type = self.mirror.mapped_type()
            object_type = mapped_type
        return object_type

    def add(self, name, object_type=None):
        mapped_type = self.mirror.mapped_type()
        if object_type is None:
            object_type = mapped_type
        elif not issubclass(object_type, mapped_type):
            raise TypeError(
                'Cannot add %r of type %r to Map %r: not a subclass of %r' % (
                    name, object_type, self.oid(), mapped_type
                )
            )
        if '.' in name:
            raise TypeError(
                'Invalid object name %r (it must be a valid attribute name).' % (name,))
        try:
            exec(name + '=None') in {}
        except:
            raise TypeError(
                'Invalid object name %r (it must be a valid attribute name).' % (name,))
        if self._mapped_names.has(name):
            raise ValueError(
                'An item %r is already mapped in %r.' %
                (
                    name, self._mng.oid()
                )
            )

        object_qualified_type_name = self._mng.get_qualified_type_name(
            object_type)
        self._mapped_names.add(name, 0)
        self._mapped_types.set_key(name, object_qualified_type_name)

        return self.get_mapped(name)


class UserMap(Map):

    def get_mapped_map(self, name):
        try:
            return self._mng.get_existing_child(name)
        except flow.MissingChildError:
            pass

        if not self.has_mapped_name(name):
            raise flow.MappedNameError(self.oid(), name)

        object_type = MorphMap
        return self._create_child(name, object_type)

    def get_user_map(self, create=False):
        map = None
        if self.has_mapped_name(getpass.getuser()):
            map = self.get_mapped_map(getpass.getuser())
        elif create:
            map = super(UserMap, self).add(getpass.getuser(), MorphMap)
        return map

    def mapped_names(self, page_num=0, page_size=None):
        map = self.get_user_map(create=False)
        if map:
            return map.get_mapped(page_num, page_size)
        return []

    def get_mapped(self, name):
        map = self.get_user_map(create=False)
        if map:
            return map.get_mapped(name)
        return None

    def add(self, name, object_type=None):
        map = self.get_user_map(create=True)
        return map.add(name, object_type)

    def remove(self, name):
        map = self.get_user_map(create=False)
        if map:
            map.remove(name)

    def clear(self):
        map = self.get_user_map(create=False)
        if map:
            map.clear()

            name = map.name()
            self._mapped_names.remove(name)
            self._mapped_types.del_key(name)

            try:
                self._mng.destroy_child(name)
            except flow.MissingChildError:
                pass

    def _get_mapped_item_type(self, mapped_name):
        map = self.get_user_map(create=False)
        if map:
            return map._get_mapped_item_type(mapped_name)
        return self.mapped_type()
