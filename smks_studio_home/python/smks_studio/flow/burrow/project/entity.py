from smks_studio.flow.common.task.tasks import TasksGroupTask


class Entity(TasksGroupTask):
    """
    Base class for Asset, Shot, Set... with common methods
    """

    pass


class EntityWithMontage(Entity):
    """
    Base class for Shot and Set since they need a montage
    """

    def get_range_with_preroll(self):
        raise NotImplementedError()
