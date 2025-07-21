# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
from kabaret import flow
from smks_kabaret.flow import SmksConnection
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput


class ActorProductChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    _task = flow.Parent(3)
    _input = flow.Parent()

    def __init__(self, parent, name):
        super(ActorProductChoice, self).__init__(parent, name)
        self._choices = dict()

    def get(self):
        if not self._choices:
            self.compute_choices()
        return super(ActorProductChoice, self).get()

    def compute_choices(self):
        from ..set import Set
        from ..set.set_dress import SetDressTask
        from ..asset.rig import RigTask

        asset = self._input.asset.get()
        if not asset:
            return []
        if isinstance(asset, Set):
            task = asset.get_task_of_type(SetDressTask, create=True)
        else:
            task = asset.get_task_of_type(RigTask, create=True)
        available = set(output.type_name() for output in task.outputs.mapped_items())
        choices = [(type.type_name(), type) for type in self._task.enabled_casting_actor_types()]
        choices = [type for type in choices if type[0] in available]

        self._choices = dict(choices)
        if choices:
            value = super(ActorProductChoice, self).get()
            if not value or value not in self._choices:
                default_choice = choices[0][0]
                if self._default_value != default_choice:
                    self.set_default_value(default_choice)
                    self.set(default_choice)
        return self._choices

    def choices(self):
        self.compute_choices()
        return list(self._choices.keys())

    def get_actor(self, actor_type=None):
        from ..asset.rig import RigTask
        from ..set.set_dress import SetDressTask
        from ..set import Set
        if actor_type and actor_type in self._choices:
            value = actor_type
        else:
            value = self.get()
            if not value or value not in self._choices:
                return None
        asset = self._input.asset.get()
        if isinstance(asset, Set):
            task = asset.get_task_of_type(SetDressTask, create=True)
        else:
            task = asset.get_task_of_type(RigTask, create=True)
        return task.get_product_of_type(self._choices[value])

    def get_actor_type(self):
        value = self.get()
        if not value or value not in self._choices:
            return None
        return self._choices[value]

    def set_actor_type(self, actor_type):
        """
        :param type[smks_studio.flow.supa_nexus.dpa.file.product.Product] actor_type:
        """
        self.compute_choices()
        for name, existing_type in self._choices.items():
            print(name, existing_type)
            if existing_type is actor_type:
                self.set(name)
                return

    def set_from_path(self, path):
        from ..set import Set
        from ..asset.rig import RigTask
        from ..set.set_dress import SetDressTask
        asset = self._input.asset.get()
        if isinstance(asset, Set):
            task = asset.get_task_of_type(SetDressTask, create=True)
        else:
            task = asset.get_task_of_type(RigTask, create=True)
        basename = os.path.basename(path)
        if not self._choices:
            self.compute_choices()
        vs_system = self.root().project().versioning_system()
        for choice, product_type in self._choices.items():

            product = task.get_product_of_type(product_type)
            if not product:
                print("Task {} of asset {} has no product {}, skipping set actor type from path".format(
                    task, asset, product_type))
                return
            file = product.get_direct_read_path()

            if (os.path.basename(file).replace(f".{vs_system.get_prod_ready_version()}", "") ==
                    basename.replace(f".{vs_system.get_prod_ready_version()}", "")):
                self.set(choice)
                return


class AssetActorInput(ProductRefInput):

    ICON = "asset"

    _asset = flow.Parent(4)

    asset = SmksConnection(flow.Object).ui(editable=False)
    cast_id = flow.Param().ui(editable=False)
    actor = flow.Param("", ActorProductChoice).watched()  # type: ActorProductChoice

    def __init__(self, parent, name):
        super().__init__(parent, name)
        if not self.product.get():
            self.compute_product()

    def child_value_changed(self, child_value):
        if child_value is self.actor:
            self.compute_product()

    def compute_product(self):
        self.product.set(self.actor.get_actor())


    def get_priority(self):
        if not self.asset.get():
            return super(AssetActorInput, self).get_priority()
        actor = self.actor.get_actor_type()
        if actor:
            return actor.INGEST_PRIORITY, self.priority.get()
        return super(AssetActorInput, self).get_priority()

    def is_ref_valid(self):
        if self.asset.get():
            return True
        else:
            return False

    def pull_to_local(self, pull_dependencies=True, progress_visitor=None):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.file.pull_to_local(pull_dependencies, progress_visitor)
        return ""

    def get_file(self):
        if not self.asset.get():
            return None
        actor = self.actor.get_actor()

        if actor:
            return actor.file
        return None

    def get_direct_read_path(self, revision_path=False, in_repo=False, version=""):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        version = version or self.version.get()
        vs_system = self.root().project().versioning_system()
        if actor:
            if not version or version == vs_system.get_prod_ready_version():
                path = actor.file.get_direct_read_path(revision_path, in_repo)
                if os.path.exists(path):
                    return path
                return actor.file.path()
            else:
                return actor.get_version_path(version)
        return ""

    def path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.file.path()
        return ""

    def summary(self):
        if not self.asset.get():
            return "UNKNOWN"
        else:
            name = self.namespace.get() or self.asset.name()
            return "%s:%s" % (name, self.actor.get())

    def _fill_ui(self, ui):
        asset = self.asset.get()
        if asset:
            ui["icon"] = asset.ICON
            asset._fill_ui(ui)

