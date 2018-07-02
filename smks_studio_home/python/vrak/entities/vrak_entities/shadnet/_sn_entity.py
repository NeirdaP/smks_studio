

from ...value_types import Color, AColor                    #@UnusedImport for convenient import in modules using this one
from ..._base_entities import VRAKEntity, Shader, Param     #@UnusedImport for convenient import in modules using this one
from ..factory import VRAKShadNetFactory                    #@UnusedImport for convenient import in modules using this one

from ..shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput #@UnusedImport for convenient import in modules using this one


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
    def create_plugin(cls, scene, **params):
        raise NotImplementedError()

    def get_plugin(self, scene):
        return self.create_plugin(scene)

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

class SN_BaseMaterial(Shader):

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def pre_cook(self, exec_context):
        self._vrscene = None
        self._material = None
        self._texture = None

    def _build_scene(self, scene):
        '''
        This must be implemented by subclass to create:
            as many VRSceneObject you need in the given scene
            self._material   -> the VRSceneObject in the scene to use as material (for ShaderAssign entities)
            self._texture    -> the VRSceneObject in the scene to use as texture (for ExtraTex entities)
        
        The scene argument is a VRScene with the special attributes:
            scene.vray -> the vray to use
            scene.cook_context -> the cook context
        
        NB: the plugins names must be unique in the scene (and each scene will have a unique namespace).
        '''
        raise NotImplementedError()
    
    def _init_vrscene(self, cook_context):
        vray = cook_context.get_vray()

        with cook_context.log_section('Create ShadNet Scene %r', self.eid):

            self._vrscene = VRScene()
            self._vrscene.vray = vray
            self._vrscene.cook_context = cook_context

            try:
                self._build_scene(self._vrscene)
            except:
                import traceback
                print(traceback.print_exc())
                raise
            
    def get_material_plugin(self, cook_context):
        if self._material is None:
            self._init_vrscene(cook_context)
        if self._material is None:
            raise Exception('SN Material %r did not build its material plugin'%(self.eid,))

        return self._material.plugin(self.eid.replace('/', '__'), cook_context.get_vray())

    def get_texture_plugin(self, cook_context):
        if self._texture is None:
            self._init_vrscene(cook_context)
        if self._texture is None:
            raise Exception('SN Material %r did not build its texture plugin'%(self.eid,))

        return self._texture.plugin(self.eid.replace('/', '__'), cook_context.get_vray())
