# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.file.substance import SubstanceProject as _SubstanceProject
from smks_studio.flow.common.action.substance import SubstanceContext
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work
from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeAction


class SubstanceProject(_SubstanceProject):

    _work = flow.Parent()

    def get_context_node(self):
        return self._work.get_context_node()


class SubstanceWorkContext(SubstanceContext):
    _work = flow.Parent()
    _task = flow.Parent(3)

    def install_context(self, env):
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        project = self.root().project()
        textures_product = self._task.get_product_of_type(TexturesFolderProduct, create=True)
        textures_path = textures_product.get_direct_write_path()
        if not os.path.isdir(textures_path):
            textures_product.file.add_to_versioning()
        self.install_plugin(os.path.join(os.path.dirname(__file__), "supa_maps_export"), dict(
            export_path=textures_path,
            project=project.name())
                            )


class TaskChoice(flow.values.ChoiceValue):

    work = flow.Parent(2)
    tasks = flow.Parent(5)

    def __init__(self, parent, name):
        super(TaskChoice, self).__init__(parent, name)
        self._tasks = {}

    def choices(self):
        if not self._tasks:
            self._compute_tasks()
        return self._tasks.keys()

    def _compute_tasks(self):
        for task in self._tasks.mapped_items():
            self._tasks[task.name()] = task
        return self._tasks

    def get_task(self):
        return self._tasks.get(self.get())


class InitializeSubstanceFrom(InitializeAction):

    _work = flow.Parent()

    from_task = flow.Param("", TaskChoice)

    def run(self, button):
        from smks_studio.flow.burrow.work_files.blender import BlenderWork
        from smks_studio.flow.burrow.products.blender.surfacing import BlenderFBXforSubstance

        if button is self.CANCEL:
            return

        task = self.from_task.get_task()
        if task:
            main_input = None
            for product in task.products.mapped_items():
                if 'ForSubstance' in product.FAMILY:
                    main_input = self._work.add_input_from_product(product)
                    self._work.main_source.set(main_input)
            if not main_input and isinstance(task, BlenderWork):
                product = task.ensure_product_from_work(None, BlenderFBXforSubstance, wait=True)
                main_input = self._work.add_input_from_product(product)
                self._work.main_source.set(main_input)

        super(InitializeSubstanceFrom, self).run(button)


class SubstanceWork(Work):

    _substance_context = flow.Child(SubstanceWorkContext)
    initialize_from = flow.Child(InitializeSubstanceFrom)

    def _injection_provider(self, slot_name, default_type):
        return SubstanceProject

    def get_context_node(self):
        return self._substance_context

    def build(self, job, worker):
        import shutil

        super(SubstanceWork, self).build(job, worker)
        project = self.root().project()
        base_file = project.common_resources.surfacing_base_file.get_direct_read_path()
        shutil.copyfile(base_file, self.file.working_path())
        if job.do_publish.get():
            self.file.do_publish("Initialize", job.do_validate.get())

