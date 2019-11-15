'''

    organ.objects.task

    Defines the Task Object.
    It is has a Planning that manage its start date and end date depending on an optional previous task,
    a lead User and a User affected to it, and a Status.

'''

# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports
from smks_studio.flow.organ.file.path import FolderMixin


class Status(flow.values.ChoiceValue):
    CHOICES = {
        None: ('Okay', 'Not Okay'),
        'Okay': ('Not Okay',),
        'Not Okay': ('Okay',),
    }

    def choices(self):
        value = self.get()
        return self.__class__.CHOICES.get(value, [])


class TaskStatus(Status):

    CHOICES = {
        None: (None, 'WAIT', 'INV', 'WIP', 'OOP'),
        'WAIT': ('INV', 'WIP', 'OOP'),
        'INV': ('WIP', 'OOP'),
        'WIP': ('RVW',),
        'RVW': ('DONE', 'RTK', 'OOP'),
        'RTK': ('WIP',),
        'DONE': ('WIP',),
        'OOP': ('WAIT', 'INV',),
    }

    retake_count = flow.Param(0)

    def _notify_stats(self, old_value, new_value):
        '''
        Called by the parent class to update stats.
        Overriden to also increment the retake_count when appropriate.
        '''
        if new_value == 'RTK':
            self.inc_retake_count()
        super(TaskStatus, self)._notify_stats(old_value, new_value)

    def inc_retake_count(self):
        self.retake_count.incr()


class InitMayaSettings(flow.Action):
    _maya_edit = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        import logging
        from .organ_procs.assets.maya import apply_maya_settings

        logger = logging.getLogger('kabaret.organ')
        apply_maya_settings(self.root().project().get_default_maya_settings_dict(), logger.debug)


class EmptyMayaContext(flow.Object):
    init_settings = flow.Child(InitMayaSettings)


class Task(flow.Object, FolderMixin):

    status = flow.Param(None, TaskStatus).ui(hidden=True)
    environment_namespace = flow.Computed().ui(hidden=True)
    maya_context = flow.Child(EmptyMayaContext).ui(hidden=True)

    @classmethod
    def departments(cls):
        return [cls.__name__.title()]

    def on_validate(self, rvs_file):
        '''
        Will be called by children reversion files when the VALID version changes.
        Default is to do nothing, subclasses can react by overriding.
        '''
        pass

    def compute_child_value(self, child_value):
        if child_value is self.environment_namespace:
            child_value.set(self.env_namespace())
        else:
            super(Task, self).compute_child_value(child_value)

    def env_namespace(self):
        return 'Default'

    def summary(self):
        return self.status.get()

    def get_maya_context(self):
        return self.maya_context

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            return
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in self.departments())
