import getpass

from kabaret.flow.values import HashValue
from kabaret import flow


class UserValue(HashValue):

    def set(self, value):
        value = self.validate(value)
        self.set_key(getpass.getuser(), value)
        self.notify()

    def get(self):
        try:
            if not self.has_key(getpass.getuser()):
                return self._default_value
            return self.get_key(getpass.getuser())
        except:
            return self._default_value

    def validate(self, value):
        return value


class OverrideUserValueAction(flow.Action):

    _parent = flow.Parent(2)
    _value = flow.Parent()
    your_value = flow.Param()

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
        self.set_key(self.DEFAULT_KEY, value)
        self.notify()

    def user_override(self, value):
        super(CustomizableValue, self).set(value)

    def revert_to_default(self):
        super(CustomizableValue, self).set(None)
        super(CustomizableValue, self).revert_to_default()

    def get(self):
        try:
            if self.has_key(getpass.getuser()):
                value = self.get_key(getpass.getuser())
                if value is not None:
                    return value
            return self.get_key(self.DEFAULT_KEY)
        except:
            value = self._mng.get_value(self._default_value)
            self._mng.del_value()
            self.set(value)
            return value

    def has_been_overridden(self):
        try:
            return self.has_key(getpass.getuser()) and self.get_key(getpass.getuser()) is not None
        except:
            return False

    def _fill_ui(self, ui):
        if self.has_been_overridden():
            ui['label'] = (ui.get('label') or self.name().title()) + '(*)'
            ui['icon'] = 'overriden_value'


class CustomizableParam(flow.Param):
    _DEFAULT_VALUE_TYPE = CustomizableValue
