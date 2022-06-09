import six
from ..flow.object import SmksObjectType, SmksDocumented
from kabaret.flow.values import Value


class SmksValue(six.with_metaclass(SmksObjectType, Value, SmksDocumented)):
    """
    a SMKS version of flow.values.Value
    change watching behavior to get old value in child_value_changed method
    """

    ICON = 'value'
    DEFAULT_EDITOR = None

    def __init__(self, parent, name):
        super(SmksValue, self).__init__(parent, name)
        self._default_value = None
        self._watched = False

    def set_watched(self, b):
        self._watched = bool(b)

    def notify(self, old_value, new_value):
        """
        Subclasses can override this to do something after values change.
        Default implementation calls 'child_value_changed' in the parent object
        if self._watched is True.
        """
        if self._watched:
            try:
                self._mng.parent.child_value_changed(self, old_value, new_value)
            except TypeError:
                self._mng.parent.child_value_changed(self)

    def set_default_value(self, value):
        self._default_value = value

    def revert_to_default(self):
        self.set(self._default_value)

    def set(self, value):
        old_value = self._mng.get_value(self._default_value)
        if value == self._default_value:
            self._mng.del_value()
        else:
            self._mng.set_value(value)
        self.notify(old_value, value)

    def get(self):
        return self._mng.get_value(self._default_value)
