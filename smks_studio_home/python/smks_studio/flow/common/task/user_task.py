"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import time

from kabaret import flow

from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.user import UserType

from . import Task
from .tasks import Tasks
from ..user import User


class AssignmentUserChoices(flow.values.ChoiceValue):
    _task = flow.Parent(3)

    def __init__(self, name, parent):
        super(AssignmentUserChoices, self).__init__(name, parent)
        self.users = {}
        try:
            self.set(self.choices()[0])
        except IndexError:
            pass

    def choices(self):
        if not self.users:
            self.users = self._task.available_users()
        return list(self.users.keys())

    def get_user(self):
        return self.users[self.get()]


class AssignSomeone(SmksAction):
    USER_RESTRICTION = UserType.LEAD_ARTIST

    _assigned_user = flow.Parent()
    assigned = flow.Param("", AssignmentUserChoices)

    CANCEL, OK = "Cancel", "Set"
    DEFAULT_MESSAGE = "Assign a member:"

    def get_buttons(self):
        if self.assigned.choices():
            return super(AssignSomeone, self).get_buttons()
        else:
            self.message.set("There is no member to assign :'(")
            return [self.CANCEL]

    def run(self, button):
        if button == self.OK:
            self._assigned_user.assign(self.assigned.get_user())


class AssignYourself(SmksAction):
    USER_RESTRICTION = UserType.LEAD_ARTIST

    _assigned_user = flow.Parent()
    _task = flow.Parent(2)

    CANCEL, OK = "Cancel", "Set"
    DEFAULT_MESSAGE = "Assign yourself ?"

    def allow_context(self, context):
        if not super(AssignYourself, self).allow_context(context):
            return False
        current_user = self.root().session().cmds.Flow.current_user()
        return current_user["name"] in self._task.available_users()

    def run(self, button):
        if button == self.OK:
            users = self._task.available_users()
            current_user = self.root().session().cmds.Flow.current_user()
            self._assigned_user.assign(users[current_user["name"]])


class Reset(SmksAction):
    USER_RESTRICTION = UserType.TD
    _assigned_user = flow.Parent()

    CANCEL, OK = "Nope !", "Do It !"

    def allow_context(self, context):
        if not super(Reset, self).allow_context(context):
            return False
        try:
            return bool(self._assigned_user.get())
        except flow.MissingRelationError:
            return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Remove %s from this task ?" % self._assigned_user.get().name())
        return super(Reset, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return

        if self._assigned_user.user.get():
            self._assigned_user.reset()


class AssignedUser(User.ref_type()):
    _task = flow.Parent()

    assign_someone = flow.Child(AssignSomeone).ui(hidden=True)
    assign_yourself = flow.Child(AssignYourself).ui(hidden=True)
    reset_action = flow.Child(Reset).ui(label="Reset", hidden=True)

    def _assert_source_compatible(self, object):
        pass

    def _validate_source_object(self, source_object):
        import inspect
        if self.SOURCE_TYPE.__name__ in [_class.__name__ for _class in inspect.getmro(source_object.__class__)]:
            return source_object
        raise flow.values.RefSourceTypeError(
            'This is not a %s' % (self.SOURCE_TYPE.__name__,))

    def set(self, new_source_object):
        source_object = self.get()
        if source_object:
            source_object._mng.remove_ref(self)
        super(flow.values.Ref, self).set(None)
        super(AssignedUser, self).set(new_source_object)

    def get(self):
        if self.source_object is None:
            source_oid = self.get_source_oid()
            if source_oid is None:
                return None
            self.source_object = self.root().session().get_actor('Flow').get_object(source_oid)
        return self.source_object

    def assign(self, user):
        self.set(user)
        user.assigned_tasks.touch()
        self.touch()

    def reset(self):
        if not self.get():
            return
        self.get().remove_task(self._task)
        self.set(None)
        self.touch()

    def summary(self):
        user = self.get()
        if user:
            return "<h4>%s</h4>" % user.name()
        return "Nobody"


class UserTask(Task):

    _parent = flow.Parent(2)

    assigned = flow.Child(AssignedUser).ui(editable=False)

    def available_users(self):
        """
        :return: a dict of (name, user_object) for each assignable user
        """
        return self.root().project().team.users()


class UserTasks(Tasks):

    @classmethod
    def mapped_type(cls):
        return UserTask

    def columns(self):
        return ['Title', 'Type', 'Assigned', 'Status']

    def _fill_row_cells(self, row, task):
        super(UserTasks, self)._fill_row_cells(row, task)
        row.update(dict(
            Assigned=task.assigned.summary()
        ))


class AskReview(flow.Action):

    _version_ref = flow.Parent()
    _task = flow.Parent(4)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Create review task for '%s %s' in '%s'" %
                         (self._task.product_filename(), self._version_ref.product_version.get().name(),
                          self._task._tasks._mng.parent.name()))
        return super(AskReview, self).get_buttons()

    def run(self, button):
        task = self._task._tasks.add("%s_Review" % self._task.name(), self._task.review_task_type())
        task.init(self._version_ref.product_version.get())
        task.status.set("To do")
        return self.get_result()


class SetStatusAction(flow.Action):
    _review_task = flow.Parent()
    comment = flow.SessionParam("").ui(editor="textarea")

    CANCEL, RUN = "Cancel", "Run"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.RUN]

    def status_value(self):
        raise NotImplementedError

    def run(self, button):
        if button != self.CANCEL:
            if self.comment.get():
                comment = "%s\n\nReview %s:\n%s" % (
                    self._review_task.version_ref.product_version.get().comment.get(),
                    time.ctime(time.time()),
                    self.comment.get()
                )
                self._review_task.version_ref.product_version.get().comment.set(comment)
            self._review_task.version_ref.product_version.get().status.set(self.status_value())


class ValidateAction(SetStatusAction):

    RUN = "Validate"

    def status_value(self):
        return "Valid"


class DeprecatedAction(SetStatusAction):
    RUN = "Deprecate"

    def status_value(self):
        return "Deprecated"


class AskRetakeAction(SetStatusAction):
    RUN = "Ask Retake"

    def status_value(self):
        return "Retake"


class ProductReviewTask(UserTask):

    _tasks = flow.Parent()
    validate = flow.Child(ValidateAction)
    make_deprecated = flow.Child(DeprecatedAction)
    ask_retake = flow.Child(AskRetakeAction)

    # def init(self, product_version):
    #     self.version_ref.product_version.set(product_version)
    #
    # def get_workspace(self):
    #     raise NotImplementedError()
    #
    # def product_filename(self):
    #     return self.version_ref.product_version.get().product.filename()
