

from kabaret import flow


class UserCards(flow.Map):

    user = flow.Parent()


class UserGroupValue(flow.values.ChoiceValue):

    CHOICES = ['Dev', 'Lead', 'Prod', 'Manager', 'Other']

    @classmethod
    def default(cls):
        return cls.CHOICES[-1]

class User(flow.Object):

    # NB: we can't use anything else than 0 as the default to voting_points or going back to
    # the default value will remove the entry in db and decr will fuck up :/
    voting_points = flow.IntParam(0)
    cards = flow.Child(UserCards)

    with flow.group('Config'):
        group = flow.Param(UserGroupValue.default(), UserGroupValue)
        active = flow.Param(True).ui(editor='bool')
        email = flow.Param()

class AddUserAction(flow.Action):

    _team = flow.Parent()

    login = flow.Param()
    group = flow.Param(UserGroupValue.default(), UserGroupValue)
    email = flow.Param()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Create User']

    def run(self, button):
        login = self.login.get().strip()
        if self._team.has_mapped_name(login):
            self.message.set(
                '<font color=red>User %r already exists !</font>'%(login,)
            )
            return self.get_result(close=False)

        user = self._team.add(login)

        group = self.group.get()
        user.group.set(group)

        email = self.email.get().strip() or '%s@supamonks.com'%(login,)
        user.email.set(email)
        self._team.touch()

class Team(flow.Map):

    ICON = ('icons.gui', 'team')

    add_user = flow.Child(AddUserAction)

    def mapped_type(cls):
        return User

    def columns(self):
        return ['Login', 'Group', 'Active', 'EMail']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Login=item.name(),
            Group=item.group.get(),
            Active='',
            EMail=item.email.get(),
        ))

    def _fill_row_style(self, style, item, row):
        group = item.group.get()
        icon = {
            'Lead': 'user-lead',
            'Dev': 'user-md-symbol',
            'Prod': 'user-admin',
            'Manager': 'user-admin',
        }.get(group, 'user')

        active_icon = not item.active.get() and 'check-box-empty' or 'check'

        style['icon'] = ('icons.gui', icon)
        style['Active_icon'] = ('icons.gui', active_icon)
