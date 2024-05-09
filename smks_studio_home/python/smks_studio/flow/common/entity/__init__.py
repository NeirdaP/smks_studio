import os

from kabaret import flow
from smks_studio.flow.burrow.project.casting import Casting
from ..settings.montage import Montage

from ..task import Task
from ..task.tasks import Tasks


class Entity(Task):
    """
    An entity is a list of tasks
    It can be an Asset, a Shot, a Set...
    """

    TYPENAME = "Group"

    status = flow.Param("").ui(hidden=True)
    # casting = flow.Child(Casting).ui(show_filter=True)  -> TODO: move Casting into flow.common

    tasks = flow.Child(Tasks).ui(expanded=True,
                                 columns_width=(20, 20, 10, 20),
                                 default_height=400, auto_fit=False)

    def get_tasks(self):
        return self.tasks

    def get_task(self, task_name):
        """
        :rtype: Task
        """
        return self.tasks.get_mapped(task_name)

    def get_task_of_type(self, task_type, create=False, strict=False):
        """
        :param type task_type:
        :param bool create: create a task of this type if not exists
        :param bool strict: if True, find exactly this type and not a subclass
        :rtype: smks_studio.flow.common.task.product_task.ProductTask
        """
        return self.tasks.get_task_of_type(task_type, create=create, strict=strict)

    def add_task(self, task_name, task_type=None):
        """
        :rtype: Task
        """
        return self.tasks.add(task_name, task_type)

    def available_task_types(self):
        from ..task.product_task import ProductTask

        return {
            ProductTask.TYPENAME: ProductTask,
            Entity.TYPENAME: Entity,
        }

    def get_task_duration(self):
        _max = 0
        for task in self.tasks.mapped_items():
            _max = max(_max, task.start.get() + task.get_duration())
        return _max

    def is_connected_to_prod_tracker(self):
        # TODO: is_connected name is too generic
        return self.is_connected()

    def update_from_prod_tracker(self):
        from smks_studio.flow.common.prod_trackers import InvalidIDError
        from smks_studio.flow.common.prod_trackers.exceptions import TaskNotFoundError
        from ..task.product_task import ProductTask

        # super(Entity, self).update_from_prod_tracker()
        task_id = self._prod_tracker_id.get()
        if not task_id:
            return

        prod_tracker = self.root().project().production_tracker_client()
        try:
            tasks = prod_tracker.get_shot_tasks(task_id)
        except InvalidIDError:
            try:
                tasks = prod_tracker.get_asset_tasks(task_id)
            except InvalidIDError:
                self._prod_tracker_id.set(None)
                return

        for task in tasks:
            task_name = task['type']['name']
            if not self.tasks.has_mapped_name(task_name):
                continue  # do not add all kitsu tasks
            else:
                task_object = self.tasks.get_mapped(task_name)
            task_object._prod_tracker_id.set(task['id'])
            self.tasks.set_mapped_score(task_name, task['type']['priority'])

            try:
                task_object.update_from_prod_tracker()
            except TaskNotFoundError as e:
                self.logger.debug(str(e))

    def object_from_path(self, path):
        from kabaret import flow

        self_path = os.path.realpath(self.path())

        if self_path in path:
            if self_path == path:
                return self
            else:
                task_name = path[len(self_path):]
                if task_name.startswith(os.sep):
                    task_name = task_name[1:]
                task_name = task_name.split(os.sep, 1)[0]

                try:
                    child = self.get_task(task_name)
                    result = child.object_from_path(path)
                except (AttributeError, TypeError, flow.MappedNameError):
                    pass
                else:
                    if result:
                        return result
        return None

    def full_name(self):
        """
        Implement this by returning the conformed name of the entire path of the task
        Can be used for scene names for example
        """
        raise NotImplementedError()


class EntityWithMontage(Entity):
    """
    Base class for Shot and Set since they need a montage
    """
    casting = flow.Child(Casting).ui(show_filter=True)
    montage = flow.Child(Montage)

    def get_montage(self):
        return self.montage

    def get_cameras(self):
        return []

    def get_casting_info(self, base_casting=None):
        '''
        Return a dict of:
             casted_id -> [bank, asset_type, name, index, namespace, for_anim]

        Used by some clients with client.cmds.Projects.call()
        '''
        return self.get_casting().get_casting_info(base_casting)

    def set_montage(self, montage):
        self.montage.first.set(montage.first.get())
        self.montage.last.set(montage.last.get())

    def get_scene_range(self):
        return self.montage.get_scene_range()

    def set_scene_range(self, first, last):
        self.montage.set_scene_range(first, last)

    def get_range_with_preroll(self):
        return self.get_montage().get_range_with_preroll()
