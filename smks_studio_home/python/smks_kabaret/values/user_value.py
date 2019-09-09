import getpass

from kabaret.flow.values import HashValue


class UserValue(HashValue):

    DEFAULT_EDITOR = None

    def set(self, value):
        self.set_key(getpass.getuser(), value)

    def get(self):
        if not self.has_key(getpass.getuser()):
            self.set(self._default_value)
        return self.get_key(getpass.getuser())
