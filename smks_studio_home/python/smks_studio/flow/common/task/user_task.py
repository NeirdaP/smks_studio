"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import time

from kabaret import flow

from smks_kabaret.flow.action import SmksAction

from smks_studio.flow.common.user import UserType

from . import Task
from .tasks import Tasks
from ..user import User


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
