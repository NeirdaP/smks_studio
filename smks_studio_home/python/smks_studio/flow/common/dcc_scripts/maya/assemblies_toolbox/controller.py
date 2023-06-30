# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """


class AssemblyController(object):

    def available_actors_type(self):
        """
        :return: list of available Actor type
        """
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

    def switch_actor(self, ref, actor_namespace, target_type):
        """
        Switch reference path of the given actor
        :param ref: reference node
        :param actor_namespace:
        :param target_type:
        :return:
        """
        raise NotImplementedError()


class MayaAssemblyController(AssemblyController):

    def available_actors_type(self):
        return ["GPU", "Layout", "Anim"]

    def get_actors_namespaces(self):
        from .maya_functions import get_reference
        return get_reference()

    def available_actors_types_for(self, actor_namespace):
        return ["GPU", "Layout", "Anim"]

    def switch_actor(self, ref, actor_namespace, target_type):
        from .maya_functions import replace_reference
        replace_reference(ref, actor=target_type)


class KabaretAssemblyController(AssemblyController):
    ACTORS = {}

    def __init__(self, task, work):
        super(KabaretAssemblyController, self).__init__()
        self._task = task
        self._work = work

    def available_actors_type(self):
        return list(self.ACTORS.keys())

    def get_actors_namespaces(self):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        return [input.namespace.get() for input in self._task.inputs.mapped_items()
                if isinstance(input, AssetActorInput)]

    def get_input_from_namespace(self, namespace):
        if namespace.startswith(":"):
            namespace = namespace[1:]
        if ":" in namespace:
            try:
                set_input_name, ref_actor_name = namespace.split(":")
            except ValueError:
                raise RuntimeError("Namespace {} is not handled by the pipe".format(namespace))
            else:
                set_input = self._task.inputs.get_mapped(set_input_name)
                return set_input.actors.get_mapped(ref_actor_name)
        else:
            return self._task.inputs.get_mapped(namespace)

    def available_actors_types_for(self, actor_namespace):
        """
        return actors types names for the giving actor
        :param actor_namespace:
        :return: list of available Actor type for given actor
        """
        from kabaret import flow
        try:
            return self.get_input_from_namespace(actor_namespace).actor.choices()
        except flow.MappedNameError as e:
            print(e)
            return self.available_actors_type()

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

    def switch_actor(self, ref, actor_namespace, target_type):
        from kabaret import flow

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.utils.file import make_smart_path
        input = self.get_input_from_namespace(actor_namespace)

        try:
            input.actor.set(target_type)
        except flow.MappedNameError:
            # TODO: what can we do ?
            pass

        ref_transforms = utils.cmds.ls("{}:*".format(actor_namespace), type="transform")
        if not ref_transforms:
            original_parent = None
        else:
            original_parent = utils.cmds.listRelatives(utils.roots_of([ref_transforms[0]]), p=True)

        if self._work.file.is_local():
            local_path = input.pull_to_local()
            new_nodes = utils.change_reference(ref, local_path)
            self._work.file.notify_local_dependency(local_path, input)
        else:
            path = make_smart_path(input.get_direct_read_path())
            if path.replace('\\', '/') != utils.reference_path(ref).replace('\\', '/'):
                new_nodes = utils.change_reference(ref, path)
            else:
                return
            self._work.file.notify_dependency(path, input)

        new_nodes = utils.cmds.ls(new_nodes, type="transform")
        if not new_nodes or not original_parent:
            return

        ref_roots = utils.roots_of(new_nodes)
        for ref_root in ref_roots:
            ref_parent = utils.cmds.listRelatives(ref_root, p=True)
            if not ref_parent == original_parent[0]:
                try:
                    utils.cmds.parent(ref_root, original_parent[0])
                except Exception:
                    pass
