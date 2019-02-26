from vrak.entities._base_entities import VRAKEntity, Shader
from vrak.entities.vrak_entities.maya_to_vrak import VRScene


def _get_sub_entity(ent, exec_context, sub_name):
    try:
        item = exec_context.app.session().stage().scene().get(ent.eid+'/'+sub_name, auto_create=False)
    except KeyError:
        return None

    if not item.is_branch_active():
        return None
        
    ent = item.entity()
    if not isinstance(ent, SN_BaseEntity):
        return None
    return ent


class SN_BaseEntity(VRAKEntity):
    
    @classmethod
    def create_plugin(cls, scene, cook_context, **params):
        raise NotImplementedError()

    def get_plugin(self, scene, cook_context):
        return self.create_plugin(scene, cook_context)

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)


class SN_BaseMaterial(Shader):

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def _build_scene(self, scene, cook_context):
        '''
        This must be implemented by subclass to create:
            as many VRSceneObject you need in the given scene
            self._material   -> the VRSceneObject in the scene to use as material (for ShaderAssign entities)
            self._texture    -> the VRSceneObject in the scene to use as texture (for ExtraTex entities)
        
        NB: the plugins names must be unique in the scene (and each scene will have a unique namespace).
        '''
        raise NotImplementedError()

    def _create_vrscene(self, cook_context):
        scene = VRScene()
        self._build_scene(scene, cook_context)
        return scene

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.eid+'_material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.eid+'_texture')
