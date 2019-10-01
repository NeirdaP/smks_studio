from kabaret import flow


class Notification(flow.Object):

    source = flow.Param()
    message = flow.Param()


class Notifications(flow.Map):

    _last_notification_id = flow.Param(0, flow.values.IntValue)

    def mapped_type(cls):
        return Notification

    def add(self, name="", object_type=None):
        if not name:
            name = "N%05d" % self._last_notification_id.get()
        self._last_notification_id.incr()
        super(Notifications, self).add(name, object_type)

