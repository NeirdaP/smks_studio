'''

    organ.objects.users

    Defines classes to store user informations.

'''

import kabaret.flow2 as flow

class UserTasks(flow.Object):
    '''
    A handle used to set Users on tasks' "User" connection.
    '''

    # @classmethod
    # def _create_value_store(cls, parent, name):
    #     return MemoryValueStore()

    # test_in_tasks = flow.Param(None)


class UserLeads(flow.Object):
    '''
    A handle used to set Users on tasks' "User" connection.
    '''

    # @classmethod
    # def _create_value_store(cls, parent, name):
    #     return MemoryValueStore()

    # test_in_leads = flow.Param(None)


class User(flow.Object):
    '''
    The name of the User objectslib is used as login.
    '''

    ICON = 'user'

    full_name = flow.Param()
    mail = flow.Param()

    tasks = flow.Child(UserTasks)
    leads = flow.Child(UserLeads)


class CreateUserAction(flow.Action):
    _team = flow.Parent()

    login = flow.Param()
    full_name = flow.Param()
    mail = flow.Param()

    def run(self):
        login = (self.login.get()).strip()
        login = str(login)  # prevent unicode...

        full_name = (self.full_name.get()).strip()
        full_name = str(full_name)  # prevent unicode...

        mail = (self.mail.get()).strip()
        mail = str(mail)  # prevent unicode...

        team = self._team

        logins = team.names()
        if login in logins:
            self.message.set('The user %r already exists.' % (login,))
            return

        try:
            object = team.add(login, full_name, mail)
        except Exception as err:
            self.message.set('Error: %s' % (err,))
            raise
        else:
            self.login.set('')
            self.full_name.set('')
            self.mail.set('')
            self.message.set('User %r Created' % (login,))


class Team(flow.Map):
    '''
    A collection of Users.
    '''

    ICON = 'team'

    create_user = flow.Child(CreateUserAction)

    def add(self, login, full_name, mail):
        user = super(Team, self).add(login, User)
        user.full_name = full_name
        user.mail = mail
        return user


class Teams(flow.Map):
    '''
    A collection of Teams
    '''

    @classmethod
    def mapped_type(cls):
        return Team
