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
