'''




'''

from . import stage as _stage
from . import values
from . import file_protocol
                
class Session(object):
    
    def __init__(self, app):
        self._app = app
        self._file_protocols = [file_protocol.FileProtocol]
        self._stages = []
        self._stage = None

    def plugins(self):
        return self._app.plugins()
    
    def get_value_type(self, type_name):
        try:
            value_type = eval(type_name, self.plugins().get_value_type_namespace().as_context())
        except:
            return None
        else:
            return value_type
    
    def convert_value_dict(self, dict):
        ret = {}
        for k, v in dict.items():
            ret[k] = self.interpret_value(v)
        return ret
    
    def convert_value(self, value, new_value_type):
        if hasattr(new_value_type, 'from_value'):
            return new_value_type.from_value(value)
        elif hasattr(value, 'evaluated'):
            try:
                return new_value_type(value.evaluated())
            except:
                pass
        try:
            return new_value_type(value)
        except:
            try:
                return new_value_type()
            except:
                raise ValueError('Could not convert %r to a %r'%(value, new_value_type))
            
    def interpret_value(self, value):
        namespace = self.plugins().get_value_type_namespace()
                        
        if isinstance(value, basestring):
            if value.lstrip().startswith('='):
                return values.Expression.from_string(value)
#            elif value.lstrip().startswith('@'):
#                return values.Ref.from_string(value)
            
            try:
                o = eval(value, namespace.as_context())
            except:
                #print '   could not convert basestring to object'
                #import traceback
                #traceback.print_exc()
                return value
            else:
                #print '    found %r'%(o,) 
                return o
        
        if namespace.has_object(value.__class__):
            #print '    KNOWN TYPE' 
            return value
        else:
            try:
                v = eval(repr(value), namespace.as_context())
            except:
                raise Exception(
                    'Invalid value %r (does not represent itself in repr()).'%(
                        value,
                    )
                )
            if v != value:
                raise Exception(
                    'Invalid value %r (should be one of the registered '
                    'Value types or the representation of one).'%(
                        value,
                    )
                )
        #print '     OK'
        return value
    
    def clear_file_protocols(self):
        self._file_protocols = []
        
    def add_file_protocol(self, protocol):
        self._file_protocols.insert(0, protocol)
    
    def get_read_protocol(self, url):
        for protocol in self._file_protocols:
            if protocol.can_read(url):
                return protocol(self, url)
        raise ValueError('Could not find a file protocol to read from %r'%(url,))
        
    def get_write_protocol(self, url):
        for protocol in self._file_protocols:
            if protocol.can_write(url):
                return protocol(self, url)
        raise ValueError('Could not find a file protocol to write to %r'%(url,))
    
    def get_protocol_presets(self):
        ret = {}
        for protocol in self._file_protocols:
            ret[protocol.protocol_name()] = protocol.get_presets(self)
        return ret
    
    def clear(self):
        self._stages = []
        self._stage = None
        
    def stage(self):
        return self._stage
    
    def get_stage_id(self, stage):
        return stage.filename() or id(stage)
    
    def get_stages_ids(self, stages):
        return [ self.get_stage_id(stage) for stage in stages ]
    
    def get_all_stage_ids(self):
        return [self.get_stage_id(self._stage)]+[ self.get_stage_id(s) for s in self._stages ]
    
    def get_stage(self, stage_id):
        if self._stage is not None and stage_id == self.get_stage_id(self._stage):
            return self._stage
        for stage in self._stages:
            if stage_id == self.get_stage_id(stage):
                return stage
        return None
    
    def get_opinion(self, opinion_id):
        stage = self.get_stage(opinion_id[0])
        if stage is None:
            raise ValueError('Stage for Opinion with id %r not found.'%(opinion_id,))
        return stage.find_opinion(opinion_id[1:])
    
    def create_entity(self, kind, eid, properties):
        return self.plugins().entities().create(kind, eid, properties)
    
    def _on_opinion_touch(self, touched):
        self._app._on_model_update('Opinion', touched.uid())
    
    def _on_scene_item_touch(self, touched):
        self._app._on_model_update('SceneItem', touched.path())
        
    def new(self):
        self.clear()
        self._stage = _stage.Stage(self)
        
    def open(self, filename):
        self.clear()
        self._stage = _stage.Stage(self, filename)
    
    def include(self, filename):
        #filename = _stage.Stage.cleanup_filename(filename)
        protocol_file = self.get_read_protocol(filename)
        filename = protocol_file.cleaned_up_url()
        for stage in self._stages:
            if stage.filename() == filename:
                return stage
            
        stage = _stage.Stage(self, filename)
        self._stages.append(stage)
        return stage
    
    def save(self, forced=False):
        self.stage().save(allow_overwrite=forced)
    