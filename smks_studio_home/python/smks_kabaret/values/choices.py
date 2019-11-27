from kabaret import flow


class ClearChoices(flow.Action):

    _choices = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._choices.clear()


class SelectAllChoices(flow.Action):

    _choices = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._choices.set(self._choices.choices())


class FilterChoices(flow.Action):
    _choices = flow.Parent()

    filter = flow.Param('')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Filter']

    def run(self, button):
        self._choices._filter.set(self.filter.get())
        self._choices.touch()
