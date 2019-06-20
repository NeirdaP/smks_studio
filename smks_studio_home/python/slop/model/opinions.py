'''



'''
import fnmatch
#import weakref

class Opinion(object):
    
    @classmethod
    def cleanup_path(cls, path):
        
        path = path.replace('\\', '/').strip(' /')
        path = path.replace('//', '/')
        parts = [ part.strip(' /').replace(' ', '_') for part in path.split('/') ]
        return '/'.join(parts)
    
    def __init__(self, prim, path='', **data):
        super(Opinion, self).__init__()
        self._owner = prim
        if prim:
            prim._hold_opinion(self)

        self._affected_items = set()  # weakref.WeakSet() not supported under maya2012

        self._path = self.cleanup_path(path)
        self._data = data
    
    def copy(self, new_path, owner=None):
        # FIXME: this may not work for subclasses that override the __init__ signature
        # -> be sure to override the copy method in this case...
        if not owner:
            owner = self.owner()
        return self.__class__(owner, new_path, **self._data)
    
    def uid(self):
        if self._owner:
            return (self._owner.uid() or ())+(self._owner._opinion_index(self),)
        raise Exception(' NO OWNER??? ' )

    def owner(self):
        return self._owner

    def drop(self):
        self.clear_affected_items()
        if self._owner:
            self._owner._drop_opinion(self)
        self._owner = None
        
    def change_owner(self, new_owner, at_index=None):
        if new_owner == self.owner():
            index = self.owner()._opinion_index(self)
            if index == at_index:
                return
            
        self.drop()
        self._owner = new_owner
        new_owner._hold_opinion(self, at_index)
    
    def touch(self):
        self.stage().touch()
        session = self.session()
        session._on_opinion_touch(self)
        for item in self._affected_items:
            session._on_scene_item_touch(item)

    def session(self):
        if self._owner is None:
            return None
        return self._owner.session()
    
    def stage(self):
        return self._owner.stage()
    
    def variant_label(self):
        if self._owner is None:
            return ''
        return self._owner.variant_label()
    
    def label(self):
        vl = self.variant_label()
        if vl:
            return '%s <%s>'%(self.__class__.__name__, self.variant_label())
        return self.__class__.__name__
    
    def path(self):
        return self._path

    def set_path(self, path):
        self._path = path
        self.touch()
        
    def is_metadata(self):
        return False

    def affected_paths(self, full_path, path_list):
        return fnmatch.filter(path_list, full_path)
    
    def is_smart(self):
        return '*' in self._path or '?' in self._path

    def _smart_affects(self, path):
        return fnmatch.fnmatch(path, self._path)
    
    def apply_on(self, data):
        data.update(self._data)

    def iter_opinions(self, variants={}):
        return iter([])

    def get_variant_infos(self):
        return ()
    
    def get_variant_set_choices(self):
        return {}
    
    def can_merge(self, stage, path):
        return False

    def set(self, **data):
        self._data.update(
            data
        )
        self.touch()
        return self

    def find_opinion(self, uid):
        if not uid:
            return self
        raise Exception('Leaf Opinion cannot contain opinions.')

    def opinions(self):
        return []
        
    def opinions_count(self):
        return 0
    
    def to_script(self, i=0, one_liner=False, deep=True):
        INDENT = '    '
        lines = [repr(self._path)]
        lines += [ '%s=%r'%(k,v) for k, v in self._data.items() ]

        one_line_params = ', '.join(lines)
        if one_liner or len(one_line_params) < 60:
            return [i*INDENT+'set('+one_line_params+')']
        else:
            indent = ',\n'+(i+1)*INDENT
            return [i*INDENT+'set(\n'+(i+1)*INDENT+indent.join(lines)+'\n'+i*INDENT+')']

    def clear_affected_items(self):
        self._affected_items.clear()
        
    def add_affected_item(self, item):
        self._affected_items.add(item)
    
    def get_affected_items(self):
        return list(self._affected_items)
    
class _MetaDataOpinion(Opinion):
    
    def is_metadata(self):
        return True
    
    def to_script(self, i=0, one_liner=False, deep=True):
        # Must be overridden by each subclass:
        raise NotImplementedError

class SetActive(_MetaDataOpinion):
    
    def __init__(self, owner, path='', active=True):
        super(SetActive, self).__init__(owner, path, active=active)

    def to_script(self, i=0, one_liner=False, deep=True):
        return [i*'    '+'set_active(%r, %r)'%(self._path, self._data['active'])]

class SelectVariants(_MetaDataOpinion):
    
    def __init__(self, owner, path='', **variant_set_name_to_choice):
        data = {}
        for variant_set_name, choice in variant_set_name_to_choice.items():
            data['variant:'+variant_set_name] = choice
        super(SelectVariants, self).__init__(owner, path, **data)
        
    def to_script(self, i=0, one_liner=False, deep=True):
        INDENT = '    '
        lines = [repr(self._path)]
        lines += [ '%s=%r'%(k.split(':', 1)[-1],v) for k, v in self._data.items() ]

        one_line_params = ', '.join(lines)
        if one_liner or len(one_line_params) < 60:
            return [i*INDENT+'select_variants('+one_line_params+')']
        else:
            indent = ',\n'+(i+1)*INDENT
            return [i*INDENT+'select_variants(\n'+(i+1)*INDENT+indent.join(lines)+'\n'+i*INDENT+')']

class SetKind(_MetaDataOpinion):
    
    def __init__(self, owner, path='', kind=None):
        super(SetKind, self).__init__(owner, path, kind=kind)

    def to_script(self, i=0, one_liner=False, deep=True):
        return [i*'    '+'set_kind(%r, %r)'%(self._path, self._data['kind'])]

class AddNote(_MetaDataOpinion):
    
    def __init__(self, owner, path, note):
        super(AddNote, self).__init__(owner, path=path, note=note)
    
    def to_script(self, i=0, one_liner=False, deep=True):
        return [i*'    '+'add_note(%r, %r)'%(self._path, self._data['note'])]

    def apply_on(self, data):
        stage = self.stage()
        notes = data.get('_NOTES_', [])
        notes.append(dict(source=stage.filename(), short_source=stage.display_name(), text=self._data['note']))
        data['_NOTES_'] = notes

class Prim(Opinion):
    
    def __init__(self, owner, path='', **data):
        super(Prim, self).__init__(owner, path, **data)

        self._opinions = []
        self._variant_sets = []

    def _hold_opinion(self, opinion, at_index=None):
        if at_index is None:
            index = len(self._opinions)
            self._opinions.append(opinion)
        else:
            index = at_index
            self._opinions.insert(at_index, opinion)
        self.touch()
        return index

    def _drop_opinion(self, opinion):
        self.touch()
        self._opinions.remove(opinion)
    
    def _opinion_index(self, opinion):
        return self._opinions.index(opinion)
    
    def _hold_variant_set(self, variant):
        if variant.name() in [ v.name() for v in self._variant_sets ]:
            raise ValueError('A Variant Set with name %r already exists here'%(variant.name(),))

        self._variant_sets.append(variant)
        self.touch()

    def _drop_variant_set(self, variant):
        self._variant_sets.remove(variant)
        self.touch()

    def stage(self):
        if self._owner is None:
            return self #TMP:None
        return self._owner.stage()

    def opinions(self):
        return tuple(self._opinions)
    
    def opinions_count(self):
        return len(self._opinions)
    
    def find_opinion(self, uid):
        if not uid:
            return self
        if uid == self.uid():
            return self
        try:
            child = self._opinions[uid[0]]
        except:
            raise Exception('No opinion %r under %r'%(uid, self.uid()))
        return child.find_opinion(uid[1:])    

    def is_smart(self):
        return False
    
    def set(self, path='', **data):
        try:
            last = self._opinions[-1]
        except IndexError:
            opinion = Set(self, path, **data)
            return opinion
        if last.can_merge(self.stage(), path):
            return last.set(**data)
        else:
            opinion = Set(self, path, **data)
            return opinion
    
    def add_group(self, path=''):
        return Group(self, path)
        
    def add_reference(self, other, under=''):
        return Ref(self, other, under)
        
    def add_variant_set(self, name, under=''):
        return VariantSet(self, under, name)

    def get_variant_set(self, name):
        for vs in self._variant_sets:
            if vs.name() == name:
                return vs
        raise KeyError('Variant set %r not found'%(name,))
            
    def set_active(self, path='', b=True):
        return SetActive(self, path, b)

    def set_kind(self, path='', kind=''):
        return SetKind(self, path, kind)

    def select_variants(self, path, **variant_set_name_to_choice):
        return SelectVariants(self, path, **variant_set_name_to_choice)

    def add_note(self, path, note):
        return AddNote(self, path, note)
        
    def iter_opinions(self, variants={}):
        for opinion in self._opinions:
            yield opinion
    
    def to_script(self, i=0, one_liner=False, deep=True):
        INDENT = '    '
        
        if self._data:
            lines = [repr(self.path())]
            lines += [ '%s=%r'%(k,v) for k, v in self._data.items() ]
    
            one_line_params = ', '.join(lines)
            if one_liner or len(one_line_params) < 60:
                ret = [i*INDENT+'set('+one_line_params+')']
            else:
                indent = ',\n'+i*INDENT+INDENT
                ret = [i*INDENT+'set(\n'+i*'    '+indent.join(lines)+'\n'+i*INDENT+')']
        else:
            ret = []
            
        if deep:
            for opinion in self.opinions():
                ret.extend(opinion.to_script(i, one_liner, deep))
        return ret 

    def clear_affected_items(self):
        super(Prim, self).clear_affected_items()
        for opinion in self._opinions:
            opinion.clear_affected_items()

class Set(Opinion):
    def __init__(self, prim, path='', **data):
        super(Set, self).__init__(prim, path, **data)
        
    def can_merge(self, stage, path):
        # user dont like auto-merge, so:
        #return self.path() == path and self.stage() == stage
        return False


class Group(Prim):

    def to_script(self, i=0, one_liner=False, deep=True):
        INDENT = '    '
        
        lines = [repr(self.path())]
        lines += [ '%s=%r'%(k,v) for k, v in self._data.items() ]
            
        one_line_params = ', '.join(lines)
        if one_liner or len(one_line_params) < 60:
            ret = [i*INDENT+'group = add_group('+one_line_params+')']
        else:
            indent = ',\n'+i*INDENT+INDENT
            ret = [i*INDENT+'group = add_group(\n'+i*'    '+indent.join(lines)+'\n'+i*INDENT+')']

        if deep:
            ret += [i*INDENT+'with create_under(group):']
            for opinion in self.opinions():
                ret.extend(opinion.to_script(i+1, one_liner, deep))
        
        return ret

class Ref(Prim):
    
    def __init__(self, owner, referenced, under=''):
        super(Ref, self).__init__(owner, path=under)
        self._referenced = referenced

    def label(self):
        return '%s->%s' %(self.__class__.__name__, self._referenced and self._referenced.label() or None)

    def opinions_count(self):
        return self._referenced.opinions_count()
    
    def opinions(self):
        return self._referenced.opinions()
    
    def get_referenced(self):
        return self._referenced
    
    def get_stages_to_include(self):
        ref_stage = self._referenced.stage()
        if ref_stage != self.stage():
            return [ref_stage]
        return []

    def get_variant_set_choices(self):
        return self._referenced.get_variant_set_choices()

    def iter_opinions(self, variants={}):
        return self._referenced.iter_opinions(variants)

    def to_script(self, i=0, one_liner=False, deep=True):
        ref_stage = self._referenced.stage()
        if ref_stage == self.stage():
            ref = self._referenced.uid()
            cmd = 'add_reference' 
        else:
            ref = ref_stage.filename()
            cmd = 'include' 
        return ['%s(%r, under=%r)'%(cmd, ref, self.path())]
    
class Variant(Group):

    def __init__(self, variant_set, name):
        if not variant_set or not isinstance(variant_set, VariantSet):
            raise ValueError('A Variant Set must have a Variant Set as owner.')
        
        try:
            exec(name.replace(' ', '_')+'= None')
        except:
            raise ValueError('The Variant Choice name must start with a letter and contain only letters and digits.')
        
        
        self._name = name

        super(Variant, self).__init__(variant_set)

    def variant_label(self):
        vl = self._owner.variant_label()
        if vl:
            return vl+', '+self._owner.name()+':'+self._name
        return self._owner.name()+':'+self._name
    
    def get_variant_infos(self):
        '''
        This is used by the scene items to bypass the not-selected
        variants.
        '''
        return (self._owner, self.name())
    
    def name(self):
        return self._name

    def to_script(self, i=0, one_liner=False, deep=True):
        INDENT = '    '
        
        lines = [repr(self.name())]
        if self.owner().default_choice() == self.name():
            lines += ['set_default=True']

        variant_set_name = self.owner().name()
        
        one_line_params = ', '.join(lines)
        if one_liner or len(one_line_params) < 60:
            ret = [i*INDENT+self.name()+' = '+variant_set_name+'.add_choice('+one_line_params+')']
        else:
            indent = ',\n'+i*INDENT+INDENT
            ret = [i*INDENT+self.name()+' = '+variant_set_name+'.add_choice(\n'+i*'    '+indent.join(lines)+'\n'+i*INDENT+')']

        if deep:
            ret += [i*INDENT+'with create_under('+self.name()+'):']
            for opinion in self.opinions():
                ret.extend(opinion.to_script(i+1, one_liner, deep))
        
        return ret 
        
class VariantSet(Prim):
    
    def __init__(self, owner, path, name):
        if not owner:
            raise ValueError('A Variant Set must have a owner.')
        
        try:
            exec(name.replace(' ', '_')+'= None')
        except:
            raise ValueError('The Variant Set name must start with a letter and contain only letters and digits.')
        
             
        self._name = name
        self._choices = {}
        self._default_choice = None
        owner._hold_variant_set(self)

        super(VariantSet, self).__init__(owner, path)

    def label(self):
        return '%s %r'%(self.__class__.__name__, self.name())

    def name(self):
        return self._name
    
    def drop(self):
        self._owner._drop_variant_set(self)
        super(VariantSet, self).drop()
    
    def add_choice(self, name, set_default=False):
        if name in self._choices:
            raise ValueError('A choice %r already exists in the Variant Set %r'%(name, self._name))
        choice = Variant(self, name)
        if set_default or not self._choices:
            self._default_choice = name
        self._choices[name] = choice
        return choice

    def get_variant_set_choices(self):
        return {self.name(): self.get_choices()}

    def get_choices(self):
        ret = sorted(self._choices.keys())
        if self._default_choice not in ret:
            ret += [self._default_choice]
        return ret
    
    def default_choice(self):
        return self._default_choice

    def get_variant(self, choice):
        choice = choice or self.default_choice()
        try:
            return self._choices[choice]
        except KeyError:
            raise ValueError('Could not select variant choice %r: not in %r'%(choice, self.get_choices()))

    def to_script(self, i=0, one_liner=False, deep=True):
        INDENT = '    '
        lines = [repr(self.name())]
        if self.path():
            lines += [repr(self.path())]

        one_line_params = ', '.join(lines)
        if one_liner or len(one_line_params) < 60:
            ret = [i*INDENT+self.name()+' = add_variant_set('+one_line_params+')']
        else:
            indent = ',\n'+i*INDENT+INDENT
            ret = [i*INDENT+self.name()+' = add_variant_set(\n'+i*'    '+indent.join(lines)+'\n'+i*INDENT+')']

        if deep:
            for opinion in self.opinions():
                ret.extend(opinion.to_script(i, one_liner, deep))
    
        return ret 
