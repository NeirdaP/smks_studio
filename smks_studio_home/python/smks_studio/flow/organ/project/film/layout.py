# lib imports

import kabaret.flow as flow
from .anim import BaseMayaContextTools, InitializeGroup
from .casting import Casting
from .layout_split import SplitGroup
from .shot import Montage
from ...action.maya_client_actions import MayaToolActionScript
from ...event_log import EventLog
from ...file.maya import MayaScene
from ...task import Task

from .blast import PlayBlastGroup, BlastSubmitJobs


# smks_studio.flow.neopipe imports

class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    do_split = flow.Param(False).ui(editor='bool')

class LayoutScene(MayaScene):
    
    _task = flow.Parent()
    sequence = flow.Parent(2)

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        
        task_name = self._task.name()
        
        seq = self.sequence
        film = seq.film
        
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'-'+task_name+ext 


def edit_shots(layout, smks_studio_import_path):
    from ...organ_procs.maya import layout_gui as maya_layout_gui
    import sys

    if smks_studio_import_path not in sys.path:
        sys.path.append(smks_studio_import_path)
        
    print('')
    maya_layout_gui.show_panel(layout)
    
class EditShotsMayaClientAction(MayaToolActionScript):
    
    _layout = flow.Parent(2)
    
    def needs_dialog(self):
        return False
        
    def run(self, button):
        import smks_studio
        import os
        smks_studio_import_path = os.path.dirname(os.path.dirname(smks_studio.__file__))
        edit_shots(self._layout, smks_studio_import_path)
        return self.get_result(close=True)


class EditShotsStandaloneAction(EditShotsMayaClientAction):
    
    _layout = flow.Parent()


class MayaContextTools(BaseMayaContextTools):
    edit_shots = flow.Child(EditShotsMayaClientAction)
    #check_scene = flow.Child(CheckSceneClientAction)


class LayoutPlayBlastGroup(PlayBlastGroup):

    _layout = flow.Parent()

    def get_shot(self):
        return self._layout


class LayoutBlastSubmitJobs(BlastSubmitJobs):

    _layout = flow.Parent()

    def get_shot(self):
        return self._layout


class Layout(Task):
    
    sequence = flow.Parent()
    
    scene = flow.Child(LayoutScene)
    submit_blast = flow.Child(LayoutBlastSubmitJobs)
    blast = flow.Child(LayoutPlayBlastGroup)
    
    tools = flow.Child(MayaContextTools).ui(hidden=True)
    edit_shots = flow.Child(EditShotsStandaloneAction)
    
    initialize = flow.Child(InitializeGroup)

    on_validate_options = flow.Child(OnValidateParams)
        
    log = flow.Child(EventLog).ui(hidden=True)

    casting = flow.Child(Casting)
    montage = flow.Child(Montage)
    
    split = flow.Child(SplitGroup)

    def get_film_seq_shot_dept(self):
        seq = self.sequence
        film = seq.film
        
        shot_name = None
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name, seq_name, shot_name, 'Layout'
    
    def is_workcase(self):
        return False

    def get_case_asset(self):
        return None

    def get_montage(self):
        return self.montage
    
    def get_casting(self):
        return self.casting
    
    def get_maya_context(self):
        return self.tools

    def get_settings(self):
        return self.sequence.film.get_settings()

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_image_settings(self):
        return self.get_settings().image

    def get_casting_infos(self):
        '''
        Return a list of:
            [bank, asset_type, name, index, namespace, for_anim]
            
        Used by some clients with client.cmds.Projects.call()
        '''
        return self.get_casting().get_anim_casting_infos(usable_only=False)
    
    def get_shot_infos(self):
        '''
        Returns a list of:
            {'name': str, 'first': int, 'last': int, 'casting': <casting_infos>, 'anim_scene':str}
        where <casting_infos> is the same format as returned by self.get_casting_infos()
         
        Used by some clients with client.cmds.Projects.call()
        '''
        if 0: # <----- USE 1 FOR TESTS
            cast = self.get_casting_infos()
            casts = [cast, cast[1:], cast[:-1]]
            ret = []
            first = 1
            import random
            for i in range(1, 30):
                len = random.randint(10, 200)
                ret.append(
                    {
                        'name': 'P%03i'%i, 
                        'first': first, 'last':first+len, 
                        'casting':casts[random.randint(0, 2)],
                        'anim_scene': '!/path/to/scene',
                    },
                )
                first += len+1
            
        else:
            shots = self.sequence.shots
            ret = []
            for name in shots.mapped_names():
                shot = shots.get_mapped(name)
                ret.append(
                    {
                        'name': name,
                        'first': shot.montage.first.get(),
                        'last': shot.montage.last.get(),
                        'casting': shot.casting.get_anim_casting_infos(usable_only=False),
                        'anim_scene': shot.anim.scene.filename.get(),
                    }
                )
        return ret
    
    def set_shot_infos(self, infos):
        '''
        Update some Montage objectslib.
        the 'infos' argument must match the return value of self.get_shot_infos()
        (the anim_scene key is not used and can be missing)
        '''
        seq = self.sequence
        lo_montage = self.get_montage()
        min = lo_montage.first.get()
        max = lo_montage.last.get()
        for info in infos:
            shot_name = info.get('name')
            try:
                shot = seq.shots.get_mapped(shot_name)
            except flow.MissingChildError:
                print('WARNING: could not find shot named %r in %r' % (shot_name, seq.shots.oid()))
                print('Creating shot...')
                shot = seq.shots.add(shot_name)
                print('Shot %r created' % (shot.oid()))
            montage = shot.montage
            if 'first' in info:
                montage.first.set(info['first'])
            if 'last' in info:
                montage.last.set(info['last'])
            
            first = montage.first.get()
            if first < min:
                min = first 
            last = montage.last.get()
            if last > max:
                max = last
            
            project = self.root().project()
            casting = shot.casting
            current_casting_namespaces = casting.mapped_names()
            casted_infos = info.get('casting', [])
            for bank_name, asset_type, asset_name, cast_id, namespace, for_anim_scene in casted_infos:
                print('>> SYNC CASTING ADDITIONS', shot_name, namespace)
                if namespace not in current_casting_namespaces:
                    print('   ADDING IT !')
                    asset = None
                    try:
                        asset = project.banks.get_mapped(bank_name).assets.get_mapped(asset_name)
                    except:
                        if bank_name == 'bank':
                            try:
                                asset = self.sequence.film.bank.assets.get_mapped(asset_name)
                            except:
                                print('  Error Gettting %s asset in film\'s bank%s' % (asset_type, asset_name))
                                print('  Skipped...')
                        else:
                            print('  Error Gettting %s asset %s/%s' % (asset_type, bank_name, asset_name))
                            print('  Skipped...')
                    if asset is not None:
                        casting.add_asset(asset, cast_id)

            namespaces = [ i[4] for i in casted_infos]
            print('>> SYNC CASTING REMOVATIONS')
            print('   target', namespaces)
            print('   current', current_casting_namespaces)
            for ns in current_casting_namespaces:
                print('>> SYNC CASTING REMOVATIONS', ns)
                if ns not in namespaces:
                    print('   REMOVING IT !')
                    casting.remove(ns)
                    
            casting.touch()
                
        lo_montage.first.set(min)
        lo_montage.last.set(max)
         
    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.on_validate_options.do_split.get():
                self.log.add_entry('Validate Scene', 'Submitting split job [NOT YET IMPLEMENTED]')
                self.split.submit.run(self.split.submit.OK)
            else:
                self.log.add_entry('Validate Scene', 'Configured to not submit split...')

    def _sync_with_disk(self, logger, recursive=False):
        self.casting._sync_with_disk(logger, self.scene.path())
        logger('Done syncing', self.oid(), '(recursive=%r)' % (recursive,))