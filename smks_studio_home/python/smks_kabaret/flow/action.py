# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging

import six

from kabaret import flow
from .utils import indexed_relation, HelpAction, CAP_MATCHER
from .object import SmksObjectType, SmksDocumented, SmksObject


class SmksAction(six.with_metaclass(SmksObjectType, flow.Action, SmksDocumented)):
    """
    Override of flow.Action
    If you use this class, you can define DEFAULT_MESSAGE, CANCEL and OK attributes to have default
    behavior for Action (you don't have to implements needs_dialog and get_buttons)
    if DEFAULT_MESSAGE is not empty, the action will use a dialog
    Use USER_RESTRICTION to restrict action to a certain type of user (e.g. USER_RESTRICTION = UserType.LEAD_ARTIST)

    """
    CANCEL, OK = 'Cancel', 'Run'
    DEFAULT_MESSAGE = ''
    USER_RESTRICTION = None

    help__ = indexed_relation(flow.Child(HelpAction), 1).ui(label="Help", hidden=True)
    message = flow.SessionParam().ui(editor='label', wrap=True).ui(editable=False, label='',
                                                                   tooltip='')

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType

        if context and 'sub' in context.rsplit('.', 1)[-1]:
            return False

        if self.USER_RESTRICTION:
            try:
                current_user = self.root().session().cmds.Flow.current_user()
            except AttributeError:
                return False
            return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(self.USER_RESTRICTION)

        return True

    def _destroy(self):
        """
        remove from the database the keys of this object
        """
        from .map import SmksMap

        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
            child = getattr(self, rel.name)
            if isinstance(child, (SmksObject, SmksAction, SmksMap)):
                child._destroy()
            elif isinstance(child, flow.values.Value):
                child._mng.value_store._db.delete(child._mng.value_store._key(child.oid()))

    def needs_dialog(self):
        return bool(self.DEFAULT_MESSAGE)

    def unit_test(self):
        raise NotImplementedError()

    def get_buttons(self):
        if self.DEFAULT_MESSAGE:
            self.message.set(self.DEFAULT_MESSAGE)
        return [self.CANCEL, self.OK]

    def _fill_ui(self, ui):
        """
        Define a default style
        use a 'delete' icon if the action's name reference to an act of deletion ('remove, 'delete')
        make a tooltip from the `action_brief` method
        if the action needs a dialog, it add '...' to the label
        """
        super(SmksAction, self)._fill_ui(ui)

        if ui.get('icon', 'action') == 'action' and 'remove' in self.name() or 'delete' in self.name():
            ui['icon'] = 'delete'
        if ui.get("tooltip") is None:
            ui["tooltip"] = self.action_brief()

        if ui.get("label") is None and self.needs_dialog():
            title = self.name().rsplit('.', 1)[-1].replace('_', ' ')
            titles = CAP_MATCHER.findall(title)
            if titles:
                title = ' '.join(titles)
            ui["label"] = title.title() + '...'

    def action_brief(self):
        """
        :return: a string describing what's the purpose of the action, by default, it returns the action
        docstring
        """
        import inspect
        for class_ in inspect.getmro(self.__class__)[:-1]:
            if class_.__doc__:
                return class_.__doc__.split('\n:')[0]

    def set_error_message(self, message):
        """
        set a formatted string to the `message` param
        """
        from smks_studio.utils.html import error_message
        self.message.set(error_message(message))
        return self.get_result(close=False)

    def set_warning_message(self, message, solution=""):
        """
        set a formatted string to the `message` param
        you can set a second parameter to indicate how to tackle the warning
        """
        from smks_studio.utils.html import warning_message
        self.message.set("%s<br/><b>%s</b>" % (warning_message(message), solution))