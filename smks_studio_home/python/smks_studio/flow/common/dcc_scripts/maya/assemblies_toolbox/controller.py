# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
from kabaret import flow


class AssemblyController(object):

    def available_actors_types(self):
        """
        :return: list of available Actor type
        """
        raise NotImplementedError()

    def get_actor_type(self, namespace):
        return NotImplementedError()

    def get_actor_version(self, namespace):
        raise NotImplementedError()

    def get_actors_namespaces(self):
        """
        :return: list of actors namespace
        :rtype: list
        """
        raise NotImplementedError()

    def available_actors_types_for(self, actor_namespace):
        """
        return actors types names for the giving actor
        :param actor_namespace:
        :return: list of available Actor type for given actor
        """
        raise NotImplementedError()

    def available_actors_versions_for(self, actor_namespace):
        """
        :return: list of available Actors versions
        """
        raise NotImplementedError()

    def switch_actor_type(self, ref, actor_namespace, target_type):
        """
        Switch reference path of the given actor with the target type
        :param ref: reference node
        :param actor_namespace:
        :param target_type:
        :return:
        """
        raise NotImplementedError()

    def switch_actor_version(self, ref, actor_namespace, target_version):
        """
        Switch reference path of the given actor with the target version
        :param ref: reference node
        :param actor_namespace:
        :param target_version:
        :return:
        """

        raise NotImplementedError()


class MayaAssemblyController(AssemblyController):

    def available_actors_types(self):
        return ["GPU", "Layout", "Anim"]

    def get_actors_namespaces(self):
        from .maya_functions import get_reference
        return get_reference()

    def available_actors_types_for(self, actor_namespace):
        return ["GPU", "Layout", "Anim"]

    def switch_actor_type(self, ref, actor_namespace, target_type):
        from .maya_functions import replace_reference
        replace_reference(ref, actor=target_type)


class KabaretAssemblyController(AssemblyController):
    ACTORS = {}

    def __init__(self, task, work):
        super(KabaretAssemblyController, self).__init__()
        self._task = task
        self._work = work

    def available_actors_types(self):
        return list(self.ACTORS.keys())

    def get_actors_namespaces(self):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        return [input.namespace.get() for input in self._task.inputs.mapped_items()
                if isinstance(input, AssetActorInput)]

    def get_input_from_namespace(self, namespace):
        logger = logging.getLogger("kabaret.smks_studio")
        if namespace.startswith(":"):
            namespace = namespace[1:]
        if ":" in namespace:
            try:
                set_input_name, ref_actor_name = namespace.split(":")
            except ValueError:
                raise RuntimeError("Namespace {} is not handled by the pipe".format(namespace))
            else:
                try:
                    set_input = self._task.inputs.get_mapped(set_input_name)
                except flow.MappedNameError:
                    logger.info("No Set input found for namespace {} in task{}".format(namespace, self._task))
                    return
                try:
                    return set_input.actors.get_mapped(ref_actor_name)
                except flow.MappedNameError:
                    logger.info("No input found for namespace {} in set input {}".format(namespace, set_input))
                    return
        else:
            try:
                return self._task.inputs.get_mapped(namespace)
            except flow.MappedNameError:
                logger.info("No input found for namespace {} in task {}".format(namespace, self._task))
                return

    def get_actor_version(self, namespace):
        actor_input = self.get_input_from_namespace(namespace)
        if actor_input:
            return actor_input.version.get()
        else:
            logger = logging.getLogger("kabaret.smks_studio")
            logger.info("No input found for namespace {}".format(namespace))

    def get_actor_type(self, namespace):
        actor_input = self.get_input_from_namespace(namespace)
        if actor_input:
            return actor_input.actor.get()

    def available_actors_types_for(self, actor_namespace):
        """
        Returns actors types names for the given actor
        :param actor_namespace:
        :return: list of available Actor types for given actor
        """
        from kabaret import flow
        try:
            return self.get_input_from_namespace(actor_namespace).actor.choices()
        except flow.MappedNameError as e:
            print(e)
            return self.available_actors_types()

    def available_actors_versions_for(self, actor_namespace):
        """
        Returns available versions for the given actor
        :return: list of available Actor versions for given actor
        :rtype: list[str]
        """

        actor_input = self.get_input_from_namespace(actor_namespace)
        actor = actor_input.actor.get_actor()
        versions_nested_list = [entry.versions.get() for entry in actor.open_history.history.mapped_items()]
        versions = [item for sublist in versions_nested_list for item in sublist]
        return versions

    def update_actor_ref_path(self, ref, actor_namespace):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        input = self.get_input_from_namespace(actor_namespace)

        if self._work.file.is_local():
            local_path = input.pull_to_local()
            utils.light_change_reference(ref, local_path)
        else:
            path = input.get_direct_read_path()
            if path.replace('\\', '/') != utils.reference_path(ref).replace('\\', '/'):
                utils.light_change_reference(ref, path)

    def switch_actor_type(self, ref, actor_namespace, target_type):
        actor_input = self.get_input_from_namespace(actor_namespace)

        if not actor_input:
            logger = logging.getLogger("kabaret.smks_studio")
            logger.error("No input found for namespace {} in task {} when switching actor type".format(actor_namespace, self._task))
            return

        actor_input.actor.set(target_type)
        self.change_ref(ref, actor_input, actor_namespace)

    def switch_actor_version(self, ref, actor_namespace, target_version):

        actor_input = self.get_input_from_namespace(actor_namespace)
        if not actor_input:
            logger = logging.getLogger("kabaret.smks_studio")
            logger.error("No input found for namespace {} in task {} when switching actor version".format(
                actor_namespace, self._task))
            return
        actor_input.version.set(target_version)

        self.change_ref(ref, actor_input, actor_namespace)

    def change_ref(self, ref, actor_input, actor_namespace):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.utils.file import make_smart_path
        ref_transforms = utils.cmds.ls("{}:*".format(actor_namespace), type="transform")
        if not ref_transforms:
            original_parent = None
        else:
            original_parent = utils.cmds.listRelatives(utils.roots_of([ref_transforms[0]]), p=True)

        if self._work.file.is_local():
            local_path = actor_input.pull_to_local()
            new_nodes = utils.change_reference(ref, local_path)
            self._work.file.notify_local_dependency(local_path, actor_input)
        else:
            path = make_smart_path(actor_input.get_direct_read_path())
            if path.replace('\\', '/') != utils.reference_path(ref).replace('\\', '/'):
                new_nodes = utils.change_reference(ref, path)
            else:
                return
            self._work.file.notify_dependency(path, actor_input)

        new_nodes = utils.cmds.ls(new_nodes, type="transform")
        if not new_nodes or not original_parent:
            return

        ref_roots = utils.roots_of(new_nodes)
        for ref_root in ref_roots:
            ref_parent = utils.cmds.listRelatives(ref_root, p=True)
            if not ref_parent == original_parent[0]:
                utils.cmds.lockNode(ref_root, l=False)
                try:
                    utils.cmds.parent(ref_root, original_parent[0])
                except Exception:
                    pass

