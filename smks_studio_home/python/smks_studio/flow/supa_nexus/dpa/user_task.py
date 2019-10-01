import time

from kabaret import flow

from .task import Task
from .task.tasks import Tasks
from .user import User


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
        return self.users.keys()

    def get_user(self):
        return self.users[self.get()]


class AssignSomeone(flow.Action):
    _assigned_user = flow.Parent()
    assigned = flow.Param("", AssignmentUserChoices)

    CANCEL, OK = "Cancel", "Set"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self.assigned.choices():
            self.message.set("Assign a member:")
            return [self.CANCEL, self.OK]
        else:
            self.message.set("There is no member to assign :'(")
            return [self.CANCEL]

    def run(self, button):
        if button == self.OK:
            self._assigned_user.assign(self.assigned.get_user())


class Reset(flow.Action):
    _assigned_user = flow.Parent()

    CANCEL, OK = "Nope !", "Do It !"

    def needs_dialog(self):
        return self._assigned_user.user.get()

    def get_buttons(self):
        self.message.set("Remove %s from this task ?" % self._assigned_user.user.get().name())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if self._assigned_user.user.get() and button == self.OK:
            self._assigned_user.reset()


class AssignedUser(User.ref_type()):
    _task = flow.Parent()
    assign_someone = flow.Child(AssignSomeone)
    reset_action = flow.Child(Reset).ui(label="Reset")

    def assign(self, user):
        self.set(user)
        user.add_task(self._task)
        self.touch()

    def reset(self):
        if not self.get():
            return
        self.get().remove_task(self._task)
        self.set(None)
        self.touch()


class UserTask(Task):

    _parent = flow.Parent(2)

    # assign_someone = flow.Child(AssignSomeone).ui(hidden=True)
    assigned = flow.Child(AssignedUser).ui(editable=False)

    with flow.group("Planning"):
        duration = flow.Param (0, flow.values.IntValue)

    def get_duration(self):
        return self.duration.get()

    def available_users(self):
        """
        :return: a dict of (name, user_object) for each assignable user
        """
        raise NotImplementedError()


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
