# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from smks_studio.flow.supa_nexus.dpa.task.tasks import TasksGroupTask


class BankTask(TasksGroupTask):

    TYPE = "Bank Production"

    def available_task_types(self):
        from .asset import PropTask, CharTask, SetTask, CamTask

        return {
            PropTask.TYPE: PropTask,
            CharTask.TYPE: CharTask,
            SetTask.TYPE: SetTask,
            CamTask.TYPE: CamTask,
        }

