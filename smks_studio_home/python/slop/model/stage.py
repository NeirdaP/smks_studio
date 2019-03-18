'''



'''
import os
import contextlib

from . import opinions
from . import scene

class Reader(object):
    def __init__(self, stage):
        self._owner_Q = [stage]
        self._current_owner = stage
        self.stage = stage
        
    def make_context(self, additional_context):
        context = {
            'include': self._script_include,
            'create_under': self._script_create_under,
            'add_group': self._script_add_group,
            'add_variant_set': self._script_add_variant_set,
            'add_reference': self._script_add_reference,
            'set': self._script_set,
            'set_kind': self._script_set_kind,
            'set_active': self._script_set_active,
            'select_variants': self._script_select_variants,
            'add_choice': self._script_add_choice,
            'add_note': self._script_add_note,
            'lock_save': self._script_lock_save,
        }
        context.update(additional_context)
        return context
    
    @contextlib.contextmanager
    def _script_create_under(self, opinion):
        #print '-----------------------------------====== CREATE UNDER', opinion, opinion.path()
        self._owner_Q.append(opinion)
        self._current_owner = opinion
        try:
            yield
        finally:
            self._owner_Q.pop()
            self._current_owner = self._owner_Q[-1]

    def _script_include(self, filename, under=''):
        stage = self.stage.session().include(filename)
        return self._current_owner.add_reference(stage, under)
    
    def _script_add_group(self, path):
        return self._current_owner.add_group(path)
    
    def _script_add_variant_set(self, variant_set_name, under=''):
        return self._current_owner.add_variant_set(variant_set_name, under)
    
    def _script_add_reference(self, other, under=''):
        return self._current_owner.add_reference(other, under)
    
    def _script_set(self, path='', **data):
        return self._current_owner.set(path, **data)
        
    def _script_set_kind(self, path='', kind=None):
        return self._current_owner.set_kind(path, kind)
        
    def _script_set_active(self, path='', active=True):
        return self._current_owner.set_active(path, active)
        
    def _script_select_variants(self, path='', **variant_set_name_to_choice):
        return self._current_owner.select_variants(path, **variant_set_name_to_choice)
        
    def _script_add_choice(self, choice_name, set_default=False):
        return self._current_owner.add_choice(choice_name, set_default)
        
    def _script_add_note(self, path, note):
        return self._current_owner.add_note(path, note)
        
    def _script_lock_save(self, message):
        return self._current_owner.lock_save(message)
    
class Stage(opinions.Group):
    class WriteLockedError(Exception):
        pass
    
#    @classmethod
#    def cleanup_filename(cls, filename):
#        if not filename:
#            return filename
#        try:
#            protocol_name, path = filename.split('://')
#        except:
#            # Standard path...
#            return  os.path.abspath(filename).replace('\\', '/')
#        print '-+++++++++_____________', protocol_name, path
#        return protocol_name+'://'+path.replace('\\', '/')
    
    def __init__(self, session, filename=None):
        self._session = session
        super(Stage, self).__init__(None)
        
        self._save_locked = None
        self._need_save = False

        self._filename_label = '<UntitledStage>'
        if filename:
            protocol_file = session.get_read_protocol(filename)
            filename = protocol_file.cleaned_up_url()
            self._filename_label = protocol_file.as_label()
        self._filename = filename
        
        self._scene = None

        if filename:
            if protocol_file.read_exists():
                self.read()
            else:
                print('New Stage', filename)

    def uid(self):
        if not self._session:
            raise Exception('Stage without Session?!?')
            return None
        return (self._session.get_stage_id(self),)

    def label(self):
        return '[%s%s]'%(
            self.need_save() and '*' or '',
            self.display_name(),
        )

    def session(self):
        return self._session
    
    def touch(self):
        self._need_save = True
        
    def stage(self):
        return self

    def need_save(self):
        return self._need_save
    
    def display_name(self):
        return self._filename_label
    
    def filename(self):
        return self._filename
    
    def rename(self, filename, unlock_save=True):
        protocol_file = self.session().get_read_protocol(filename)
        filename = protocol_file.cleaned_up_url()
        if unlock_save and filename != self.filename():
            self._save_locked = None
        self._filename_label = protocol_file.as_label()
        self._filename = filename

    def read(self):
        if not self._filename:
            raise Exception('No filename, cannot read stage.')
        
        protocol_file = self.session().get_read_protocol(self._filename)
        if not protocol_file.read_exists():
            raise Exception('File %r does not exist, cannot read stage.'%(self._filename,))
        
        print('Reading Stage', self._filename)
        local_filename = protocol_file.get_read_local_filename()
        if local_filename != self._filename:
            print('   (local filename resolved to %r)'%(local_filename,))
            
        reader = Reader(self)
        value_types_context = self.session().plugins().get_value_type_namespace().as_context()
        
        protocol_file.read_starting()
        try:
            execfile(local_filename, reader.make_context(value_types_context))
        except Exception as err:
            import traceback
            traceback.print_exc()
            print(value_types_context)
            protocol_file.read_failed()
            raise Exception('Error reading stage file %r:\n    %s'%(self._filename, err))

        self._need_save = False
        print('Stage Loaded.')

        protocol_file.read_succeed()

    def save(self, allow_overwrite=False):
        if self._save_locked is not None:
            raise self.WriteLockedError(self._save_locked)

        protocol_file = self.session().get_read_protocol(self._filename)
        if protocol_file.write_exists() and not allow_overwrite:
            raise Exception('File %r exists, you must allow overwrite.'%(self._filename,))

        print('Saving Stage', self._filename)
        local_filename = protocol_file.get_write_local_filename()
        if local_filename != self._filename:
            print('   (local filename resolved to %r)'%(local_filename,))

        content = ['#\n# SLOP Stage File\n#\n']

        last_T = None
        for opinion in self.opinions():
            if last_T is not None and last_T != opinion.__class__:
                content.append('')
            content.extend(opinion.to_script())
            last_T = opinion.__class__

        protocol_file.write_starting()
        try:
            with open(local_filename, 'w') as fh:
                fh.write('\n'.join(content))
        except:
            protocol_file.write_failed()
            raise
        
        self._need_save = False
        protocol_file.write_succeed()
        return None

    def lock_save(self, message='This file cannot be saved (not allowed by the creator)'):
        self._save_locked = message

    def get_included_stages(self, deep=True):
        stages = []
        for opinion in self._opinions:
            if isinstance(opinion, opinions.Ref):
                for included_stage in opinion.get_stages_to_include():
                    if included_stage not in stages:
                        stages.append(included_stage)
                        if deep:
                            stages.extend(included_stage.get_included_stages())
        return stages

    def scene(self, refreshed=False):
        if self._scene is None:
            self._scene = scene.Scene(self)
        if refreshed:
            self._scene.refresh()
        return self._scene
