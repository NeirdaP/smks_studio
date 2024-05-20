import getpass

from kabaret.flow.values import HashValue, Value
from kabaret.flow.map import Map

from kabaret import flow


class UserValue(HashValue):

    def set(self, value):
        value = self.validate(value)
        self.set_key(self.root().session().cmds.Flow.current_user()["account_name"], value)
        self.notify()

    def get(self):
        try:
            current_user = self.root().session().cmds.Flow.current_user()["account_name"]
            if not self.has_key(current_user):
                return self._default_value
            return self.get_key(current_user)
        except:
            return self._default_value

    def validate(self, value):
        return value


class _MirrorOverrideValue(Value):
    """
    Value type for OverrideUserValueAction to copy the ui options of the
    value to override
    """
    _original_value = flow.Parent(2)  # type: Value

    def _fill_ui(self, ui):
        self.root().session().cmds.Flow.get_object_ui(self._original_value.oid())
        self._original_value._fill_ui(ui)


class OverrideUserValueAction(flow.Action):

    _parent = flow.Parent(2)
    _value = flow.Parent()
    your_value = flow.Param(value_type=_MirrorOverrideValue)

    CANCEL, OK = 'Cancel', 'Override'

    def allow_context(self, context):
        if context and 'menu' in context:
            return False
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._value.user_override(self.your_value.get())
        self._parent.touch()
        return self.get_result(goto=self._parent.oid())


class RemoveOverrideAction(flow.Action):

    _parent = flow.Parent(2)
    _value = flow.Parent()

    def allow_context(self, context):
        return self._value.has_been_overridden()

    def run(self, button):
        self._value.user_override(None)
        self._parent.touch()
        return self.get_result(goto=self._parent.oid())


class CustomizableValue(UserValue):

    override_for_you = flow.Child(OverrideUserValueAction)
    remove_override = flow.Child(RemoveOverrideAction)

    DEFAULT_KEY = '*'

    def set(self, value):
        value = self.validate(value)
        current_user = self.root().session().cmds.Flow.current_user()["account_name"]
        try:
            self.has_key(current_user)
        except Exception:
            self._mng.del_value()
        if self.has_key(current_user):
            existing = self.get_key(current_user)
            if existing is not None:
                self.set_key(current_user, value)
                return
        self.set_key(self.DEFAULT_KEY, value)
        self.notify()

    def user_override(self, value):
        super(CustomizableValue, self).set(value)

    def revert_to_default(self):
        super(CustomizableValue, self).set(None)
        super(CustomizableValue, self).revert_to_default()

    def get(self):
        current_user = self.root().session().cmds.Flow.current_user()["account_name"]
        try:
            if self.has_key(current_user):
                value = self.get_key(current_user)
                if value is not None:
                    return value
            return self.get_key(self.DEFAULT_KEY)
        except:
            value = self._mng.get_value(self._default_value)
            self._mng.del_value()
            self.set(value)
            return value

    def has_been_overridden(self):
        current_user = self.root().session().cmds.Flow.current_user()["account_name"]
        try:
            return self.has_key(current_user) and self.get_key(current_user) is not None
        except:
            return False

    def _fill_ui(self, ui):
        if self.has_been_overridden():
            ui['label'] = (ui.get('label') or self.name().title()) + '(*)'
            ui['icon'] = 'overriden_value'


class CustomizableParam(flow.Param):
    _DEFAULT_VALUE_TYPE = CustomizableValue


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
        current_user = self.root().session().cmds.Flow.current_user()["account_name"]
        map = None
        if self.has_mapped_name(current_user):
            map = self.get_mapped_map(current_user)
        elif create:
            map = super(UserMap, self).add(current_user, MorphMap)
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
