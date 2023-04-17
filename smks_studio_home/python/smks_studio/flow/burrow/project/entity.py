from kabaret import flow
from smks_studio.flow.common.task.tasks import TasksGroupTask
from smks_studio.flow.common.settings.montage import Montage


class Entity(TasksGroupTask):
    """
    Base class for Asset, Shot, Set... with common methods
    """

    pass


class EntityWithMontage(Entity):
    """
    Base class for Shot and Set since they need a montage
    """

    montage = flow.Child(Montage)

    def get_montage(self):
        return self.montage

    def set_montage(self, montage):
        self.montage.first.set(montage.first.get())
        self.montage.last.set(montage.last.get())

    def get_scene_range(self):
        return self.montage.get_scene_range()

    def set_scene_range(self, first, last):
        self.montage.set_scene_range(first, last)

    def get_range_with_preroll(self):
        return self.get_montage().get_range_with_preroll()
