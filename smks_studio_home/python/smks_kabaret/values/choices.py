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
    """
    Adds the possibility to have a background color on your choices
    Fill the COLORS list with the colors you want
    choices()[i] will have a background color of COLORS[i] if the color index exists,
    otherwise no background color will be displayed for this choice.
    You can change this behavior by overriding the colors() method
    """

    COLORS = []

    def _fill_ui(self, ui):
        ui["choice_colors"] = self.colors()
        ui["default_value"] = self._default_value
        ui["display_overwrite"] = True

    def set_default_value(self, value):
        if value is None:
            if self.choices():
                value = self.choices()[0]
        super().set_default_value(value)

    def colors(self):
        """
        This will be used by the editor to get the associated color of the choice
        If no color is associated to a choice, no background color will be displayed
        You can override this method by returning a dict associating colors to choices as so:
        dict[choice] = color
        :return: dict of colors associated with choices
        :rtype: dict
        """

        colors = dict()
        for i, col in enumerate(self.__class__.COLORS):
            try:
                colors[self.choices()[i]] = col
            except IndexError:
                continue

        return colors


class SmksMultiChoice(flow.values.MultiChoiceValue):
    # filter = flow.Child(FilterChoices).ui(hidden=True)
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
            if not choices:
                choices = self.choices()
            if not isinstance(value, list):
                value = [value]
            for v in value:
                if v not in choices:
                    raise ValueError(
                        'Invalid value %r. Should be one of %r' % (v, self.choices()))
        flow.values.Value.set(self, value)
