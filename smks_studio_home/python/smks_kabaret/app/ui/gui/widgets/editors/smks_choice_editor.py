from qtpy import QtWidgets, QtCore
import logging
from kabaret.app.ui.gui.widgets.editors.choice_value import ChoiceValueEditor


class SmksChoiceEditor(ChoiceValueEditor):
    """
    Implemented to avoid the Choice Value to return None if the value is not changed by the user before
    running the action.
    """
    def update(self):
        '''
        Must be implemnented to show the value returned by self.fetch_value()
        Your code should call self._on_updated() at the end.
        '''
        value, choices = self.fetch_value()  # this is because needs_choices() returns True
        if self._sorted:
            choices.sort()

        self.clear()
        choice_undefined = True
        for i, choice in enumerate(choices):
            if choice is None:
                label = ''
            else:
                label = str(choice)

            try:
                icon_ref = self._choice_icons[choice]
            except KeyError:
                icon = self.get_icon_for(label)
            else:
                icon = self.get_icon_by_ref(icon_ref)

            if icon is not None:
                self.addItem(icon, label)
            else:
                self.addItem(label)
            if choice == value:
                self.setCurrentIndex(i)
                choice_undefined = False

        if choice_undefined and self.currentText() in choices:
            self.apply()
            logger = logging.getLogger("kabaret")
            logger.debug("Warning : Default value has been set automatically. \n"
                         "You should define the default value")
