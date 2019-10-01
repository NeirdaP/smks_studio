from kabaret import flow

from ..task import todo_list
from ..notification import Notifications
from ..notification.subscriber import Subscriber


class User(flow.Object, Subscriber):

    todo = flow.Child(todo_list.TodoList).ui(expanded=True)
    notifications = flow.Child(Notifications)

    def add_task(self, task):
        self.todo.add_task(task)

    def remove_task(self, task):
        self.todo.remove_task(task)
