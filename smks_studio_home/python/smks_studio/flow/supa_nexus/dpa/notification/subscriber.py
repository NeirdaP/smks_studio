from kabaret import flow

from . import Notifications


class Subscriber(object):

    notifications = flow.Param(Notifications)

    def __init__(self):
        super(Subscriber, self).__init__()

    def handle_news(self, source, message):
        notification = self.notifications.add("")
        notification.source.set(source.oid())
        notification.message.set(message)


class Subscribable(object):

    def __init__(self):
        self.subscribers = []
        super(Subscribable, self).__init__()

    def notify(self, message=""):
        if not message:
            message = "%s has been modified" % str(self)
        for subscriber in self.subscribers:
            subscriber.handle_news(self, message)