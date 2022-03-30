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


class SmksChoiceValue(flow.values.ChoiceValue):
    COLORS = []

    def _fill_ui(self, ui):
        ui["choice_colors"] = self.colors()

    def colors(self):
        colors = dict()
        for i, col in enumerate(self.__class__.COLORS):
            try:
                colors[self.choices()[i]] = col
            except IndexError:
                continue

        return colors


class SmksMultiChoice(flow.values.MultiChoiceValue):
    clear_selection = flow.Child(ClearChoices).ui(hidden=True)
    select_all = flow.Child(SelectAllChoices).ui(hidden=True)
    filter = flow.Child(FilterChoices).ui(hidden=True)
    _filter = flow.SessionParam('')

    def unfiltered_choices(self):
        return self.CHOICES

    def choices(self):
        """
        Do not modify this function, override unfiltered_choices
        """
        filter = str(self._filter.get())
        choices = self.unfiltered_choices()
        if filter:
            filter = str(filter).lower()
            return [name for name in choices if filter in name.lower()]
        else:
            return choices

    def clear(self):
        self.set([])

    def set(self, value):
        if self.STRICT_CHOICES:
            choices = self.unfiltered_choices()
            if not isinstance(value, list):
                value = [value]
            for v in value:
                if v not in choices:
                    raise ValueError(
                        'Invalid value %r. Should be one of %r' % (v, self.choices()))
        flow.values.Value.set(self, value)
