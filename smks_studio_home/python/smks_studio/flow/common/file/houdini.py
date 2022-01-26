
from kabaret import flow
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.action.houdini import HoudiniEdit


class HoudiniScene(File):
    ICON = 'houdini'

    houdini_edit = flow.Child(HoudiniEdit).ui(label='Open in Houdini')

    #_list_dependencies_job = flow.Child(BlenderListDependenciesJob)
    #_replace_path_job = flow.Child(BlenderReplacePathJob)

    def path_extension(self):
        return 'hip'

    #def get_edit_action(self):
    #    return self.blender_edit

    def get_context_node(self):
        from smks_kabaret.utils import find_attr_in_parents
        get_context_node = find_attr_in_parents(self, "get_context_node")
        if get_context_node:
            return get_context_node()
        return None


