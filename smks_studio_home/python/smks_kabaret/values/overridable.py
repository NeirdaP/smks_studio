from kabaret.flow.values import SessionValue, ComputedValue
from kabaret import flow


class _CopyCatValue(SessionValue):

    _overridable_value = flow.Parent(2)

    def _fill_ui(self, ui):
        ui.update(self.root().session().cmds.Flow.get_object_ui(self._overridable_value.oid()))
        ui["editable"] = True


class OverrideValueAction(flow.Action):
    # does this action shows in parent's inline GUI ?
    SHOW_IN_PARENT_INLINE = False
    # does this action shows in parent's detailed GUI ?
    SHOW_IN_PARENT_DETAILS = False

    _parent = flow.Parent(2)
    _value = flow.Parent()
    new_value = flow.SessionParam(value_type=_CopyCatValue)

    CANCEL, OK = 'Cancel', 'Override'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.new_value.set(self._value.get())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._value.override(self.new_value.get())
        self._parent.touch()
        return self.get_result(goto=self._parent.oid())


class RemoveOverrideAction(flow.Action):

    _parent = flow.Parent(2)
    _value = flow.Parent()

    def allow_context(self, context):
        return self._value.has_been_overridden()

    def run(self, button):
        self._value._overridden.set(False)
        self._parent.touch()
        return self.get_result(goto=self._parent.oid())


class OverridableComputedValue(ComputedValue):

    _overridden_value = flow.Param(None)
    _overridden = flow.Param(False)

    override_action = flow.Child(OverrideValueAction).ui(label="Override")
    remove_override = flow.Child(RemoveOverrideAction)

    def override(self, value):
        self._overridden_value.set(value)
        self._overridden.set(True)
        self.notify()

    def get(self):
        if self.has_been_overridden():
            return self._overridden_value.get()
        return super(OverridableComputedValue, self).get()

    def has_been_overridden(self):
        return self._overridden.get()

    def _fill_ui(self, ui):
        if self.has_been_overridden():
            ui['label'] = (ui.get('label') or self.name().title()) + '(*)'
            ui['icon'] = 'overriden_value'


class OverridableComputed(flow.Computed):

    _DEFAULT_VALUE_TYPE = OverridableComputedValue
