
from ..._base_entities import Geom, Param, ChoiceParam
from ..factory import VRAKAlembicFactory

from ...value_types import AColor, Color, Transform, Matrix, Vector

from . import tools

from slop.app.input import Input

'''

Node TRACY_CACHEShape@node {
  transform=TransformHex("0000803F0000000000000000000000000000803F0000000000000000000000000000803F00000000000000000000000000000000000000000000000000000000");
  geometry=TRACY_CACHEShape@mesh1;
  material=TRACY_CACHE_vraymeshmtl;
  nsamples=1;
  visible=1;
  user_attributes="";
}

GeomMeshFile TRACY_CACHEShape@mesh1 {
  file="P:/PROJECTS/TRACY/System/Admin/Repository/Q24/Export/Anim/S001/P001/Q24_S001_P001-Anim-Cache/Q24_S001_P001-Anim-Cache.abc";
  anim_speed=1;
  anim_type=0;
  anim_offset=0;
  anim_override=0;
  anim_start=0;
  anim_length=0;
  primary_visibility=1;
  compute_normals=1;
  smooth_angle=30;
  compute_bbox=0;
  num_preview_faces=10000;
  use_face_sets=1;
  visibility_lists_type=0;
  visibility_list_names=ListString(
    );
  visibility_list_ids=List(
  );
}


'''

import os.path

@VRAKAlembicFactory.register
class AlembicLoader(Geom):
    
    ANIM_TYPES = (
        ('Loop', 0),
        ('Once', 1),
        ('Ping-pong', 2),
        ('Still', 3),
    )
    DEFAULT_ANIM_TYPE_NAME = 'Loop'
    ANIM_TYPE_NAMES = [ i[0] for i in ANIM_TYPES ]
    
    VISIBILITY_TYPES = (
        ('Exclude', 0),
        ('Include', 1),
    )
    DEFAULT_VISIBILITY_TYPE_NAME = 'Exclude'
    VISIBILITY_TYPE_NAMES = [ i[0] for i in VISIBILITY_TYPES ]
        
    abc_path = Param()
    
    anim_speed = Param(1)
    anim_type = ChoiceParam(ANIM_TYPE_NAMES, DEFAULT_ANIM_TYPE_NAME)
    anim_offset = Param(0)
    anim_override = Param(0)
    anim_start = Param(0)
    anim_length = Param(0)
    
    visibility_type = ChoiceParam(VISIBILITY_TYPE_NAMES, DEFAULT_VISIBILITY_TYPE_NAME)
    visibility_names = Param()
    visibility_ids = Param()
    
    early_load = Param(True)
    node_name = Param('AUTO')
    
    def __init__(self, eid, **param_values):
        super(Geom, self).__init__(eid, **param_values)
        self._SHAPE_NAMES_CACHE = None
        self._SHAPE_NAMES_CACHE_PATH = None

    def get_abc_path(self):
        return self.abc_path.replace('\\', '/')
    
    def get_anim_type(self):
        v = dict(self.ANIM_TYPES).get(self.anim_type)
        if v is None:
            raise ValueError('Unknown anim type %r in %s'%(self.visibility_type, self.eid))
        return v
    
    def get_visibility_type(self):
        v = dict(self.VISIBILITY_TYPES).get(self.visibility_type)
        if v is None:
            raise ValueError('Unknown visibility type %r in %s'%(self.visibility_type, self.eid))
        return v
    
    def get_visibility_names(self):
        v = self.visibility_names
        if not v:
            v = []
        if isinstance(v, basestring):
            v = v.split(' ')
        else:
            try:
                v = [ str(v) for v in v ]
            except:
                raise ValueError('Bad value for %s.visibility_names (should be a list of strings)'%(self.eid,))
        return v
    
    def get_visibility_ids(self):
        v = self.visibility_ids
        if not v:
            v = []
        if isinstance(v, int):
            v = [v]
        else:
            try:
                v = [ int(v) for v in v ]
            except:
                raise ValueError('Bad value for %s.visibility_names (should be a list of ints)'%(self.eid,))
        return v

    def get_node_name(self):
        node_name = self.node_name
        if node_name == 'AUTO':
            node_name = 'VRAK_%s@node'%(os.path.basename(self.abc_path),)
        return 'VRAK_%s@node'%(node_name,)
    
    def get_mesh_name(self):
        return self.get_node_name()+'@mesh'
    
    def pre_cook(self, cook_context):
        if self.early_load:
            self._load_alembic_to_vrscene(self.abc_path, cook_context)
            
    def cook(self, cook_context):
        if not self.early_load:
            self._load_alembic_to_vrscene(self.abc_path, cook_context)
    
    def _make_mesh(self, cook_context):
        mesh = cook_context.get_vray().utils.create('GeomMeshFile', self.get_mesh_name())
        
        mesh.set('file', self.get_abc_path())
        
        mesh.set('anim_speed', self.anim_speed)
        mesh.set('anim_type', self.get_anim_type())
        mesh.set('anim_offset', self.anim_offset)
        mesh.set('anim_override', self.anim_override)
        mesh.set('anim_start', self.anim_start)
        mesh.set('anim_length', self.anim_length)
        
        mesh.set('visibility_lists_type', self.get_visibility_type())
        mesh.set('visibility_list_names', self.get_visibility_names())
        mesh.set('visibility_list_ids', self.get_visibility_ids())
        
        return mesh
    
    def _make_node(self, mesh, cook_context):
        node = cook_context.get_vray().utils.create('Node', self.get_node_name())
        node.set('geometry', mesh)
        #node.set('material', cook_context.get_vray().utils.findByType('MtlMulti')[0])
        node.set(
            'transform', 
            Transform(Matrix(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)), Vector(0, 1, 0)).to_vray()
        )
        return node
    
    def _load_alembic_to_vrscene(self, path, cook_context):
        try:
            mesh = self._make_mesh(cook_context)
            node = self._make_node(mesh, cook_context)
            cook_context.log('Created Alembic Proxy: %r'%(node.name(),))
        except:
            import traceback
            traceback.print_exc()
            raise
    
    def _get_shape_names(self, exec_context):
        if self._SHAPE_NAMES_CACHE_PATH != self.abc_path:
            self._SHAPE_NAMES_CACHE_PATH = self.abc_path
            self._SHAPE_NAMES_CACHE = None
        
        if self._SHAPE_NAMES_CACHE is None:
            self._SHAPE_NAMES_CACHE = tools.get_shape_names(self.abc_path, lambda *args: exec_context.log(*args))
        
        return self._SHAPE_NAMES_CACHE
    
    @Geom.exec_name
    def clear_shape_names_cache(self, exec_context):
        self._SHAPE_NAMES_CACHE = None
        
    @Geom.exec_name
    def select_shapes(self, exec_context):
        shape_names = self._get_shape_names(exec_context)

        inputs = Input('Select Shapes from Alembic')
        inputs.add_field('Shapes', 'select_list', shape_names)
        inputs.add_button('Get All', 1)
        inputs.add_button('Get Selected Only', 2)
        inputs.add_button('Cancel', 0)
        inputs = exec_context.get_inputs(inputs)
        if not inputs.result:
            return

        if inputs.result == 2:
            # get only selected shapes
            shape_names = inputs.get_value('Shapes')
            if not shape_names:
                inputs = Input('Select Shapes from Alembic')
                inputs.add_text('No shapes were selected in the list :/')
                inputs.add_button('Duh!', 0)
                exec_context.get_inputs(inputs)
                return

        shape_names = [ i.rsplit('/', 1)[-1] for i in shape_names ]
        
        if exec_context.verbose():
            with exec_context.log_section('Selecting Alembic Shapes'):
                for shape_name in shape_names:
                    exec_context.log(shape_name)
    
        exec_context.app.cmds.item.set_properties(self.eid, [], visibility_names=' '.join(shape_names))

        