# lib imports

import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports

from ...file.path import FolderMixin
from ...file.reversion_file import ReversionFolder
from ...file.browsing.browser import FolderBrowser, MrViewerBABs, PDPlayerVersions

class BlastFolder(ReversionFolder):
    
    blast = flow.Parent()
    
    def path_basename(self):
        film, seq, shot, dept = self.blast._task.get_film_seq_shot_dept()
        if shot is None:
            return film+'_'+seq+'-'+dept+'-Blast'
        else:
            return film+'_'+seq+'_'+shot+'-'+dept+'-Blast'


class BlastImages(FolderBrowser):
    
    blast = flow.Parent()
    
    def get_root_path(self):
        return self.blast.folder.get_version_path(version='VALID')


class PublishBlastAction(flow.Action):
    '''
    This action is ment to be called by script (the PlayBlast Manager from maya anim context)
    WARNING: 
        THE ANIM SCENE MUST BE SAVED (BUT NOT PUBLISHED) BEFORE RUNNING THIS ACTION!
    '''
    
    _blast = flow.Parent()
    
    def run(self, blast_infos):
        '''
        The button must be a dict like:
            publish_message: <message to use to publish>
            validate: <bool, should the blast and the scene be validated to trigger pipeline actions>
            blast_path: <path to the local store blast folder>,
            blast_pattern: <pattern to select all the blast files inside blast_path>,
            
        The returned value is a dict like:
            version: the name of the version added to the new blast (and anim scene)
            published_path: the path of the published folder
        '''
        log = logging.getLogger('kabaret.smks_studio.blast')
        handler = logging.FileHandler(os.path.join(os.path.dirname(self._blast.get_scene().filename.get()), 'blast_log.txt'))
        stream_formatter = logging.Formatter("%(asctime)s: %(name)s - %(levelname)s: %(message)s",
                                             datefmt='%m/%d/%Y %I:%M:%S %p')
        handler.setFormatter(stream_formatter)
        log.addHandler(handler)

        publish_message = blast_infos['publish_message']
        validate = blast_infos['validate']
        src_path = blast_infos['blast_path']
        src_pattern = blast_infos['blast_pattern']

        blast_folder = self._blast.folder
        versions = blast_folder.get_incremental_versions()
        next_version = blast_folder.get_next_version(versions, default_prefix='B', forced_prefix='B')
        publish_message_with_version = publish_message+' \nversion:LastBlast\nversion:'+next_version

        log_info = ['%r=%r' % (key, value) for key, value in blast_infos.iteritems()]
        log.info("Publishing blast:\n\t-" + '\n\t-'.join(log_info))

        # Publish the scene with the auto versions
        anim_scene = self._blast.get_scene()
        if not anim_scene.is_reversioned.get() or not anim_scene.can_publish():
            raise Exception('Cannot Publish Anim Scene %r' % (anim_scene.filename.get(),))
        try:
            anim_scene.do_publish(publish_message_with_version, validate)
        except:
            import traceback
            log.error('ERROR WHILE PUBLISHING ANIM SCENE WITH BLAST:')
            log.error('Anim Scene:' + anim_scene.filename.get())
            log.error('>>>TRACE:')
            log.error(traceback.format_exc())
            log.error('<<<TRACE.')
            raise
        else:
            anim_scene.history.touch()

        # Create the blast folder revision and copy files to it:
        if not blast_folder.is_reversioned.get():
            blast_folder.do_add_to_reversion()

        log.info('Creating folder version' + next_version + ':' + blast_folder.dirname.get())
        def printer(text):
            log.info(text)
        import smks_studio.flow.organ.organ_procs.utils as utils
        utils.ensure_folder_version_exists(
            blast_folder.dirname.get(), 
            publish_message_with_version+(validate and '\nVALIDATE' or ''), 
            messager=printer
        )
        log.info('Listing Blast files to copy:')
        log.info(src_path)
        log.info(src_pattern)
        
        dst = blast_folder.get_version_path(next_version, in_repo=True)
        import glob, shutil
        to_copy = glob.glob1(src_path, src_pattern)
        for name in to_copy:
            print('Copying %s -> %s' % ('%s/%s' % (src_path, name), dst))
            shutil.copy('%s/%s' % (src_path, name), dst)

        # trigger validation pipeline if needed:
        if validate:
            anim_scene.trigger_on_validate()
            blast_folder.trigger_on_validate()

        return {
            'version': next_version,
            'published_path':dst,
        }

class ShotBABAction(MrViewerBABs):

    shot = flow.Parent(3)
    
    def _get_bab_center_shot(self):
        return self.shot

    def _get_shot_valid_blast_path(self, shot):
        blast_folder = shot.anim.blast.folder.dirname.get()
        d,b = os.path.split(blast_folder)
        return os.path.normpath(
            os.path.join(
                d,
                'VALID='+b,
                b.split('-', 1)[0]+'-anim_blasts.#.png'
            )
        )

    def _get_shot_sound(self, shot):
        return None # no sound in organ shots...
    
    def _get_blast_seq_path(self, blast_path):
        # not in blast manager, just use the last valid:
        return self._get_shot_valid_blast_path(self.shot)
            
    def _get_reel_folder(self, path):
        project = self.root().project()
        work_path = os.path.dirname(self.shot.anim.blast.folder.dirname.get())
        repo, sub = project.get_repo_path(work_path)
        path = repo+sub
        reels = os.path.join(path, 'REELS')
        if not os.path.exists(reels):
            os.makedirs(reels)
        return reels

class BlastPlayAction(PDPlayerVersions):
    
    _blast_group = flow.Parent()
    
    def _get_shot(self):
        return self._blast_group.get_shot()
    
    def _get_versioned_folder(self):
        return self._blast_group.folder

class PlayBlastGroup(flow.Object, FolderMixin):
    
    _task = flow.Parent()
    
    bab = flow.Child(ShotBABAction).ui(label='BAB')

    folder = flow.Child(BlastFolder)
    images = flow.Child(BlastImages)
    play = flow.Child(BlastPlayAction)
    
    _publish_blast = flow.Child(PublishBlastAction)
    
    def get_shot(self):
        return self._task.shot
    
    def get_scene(self):
        return self._task.scene
    
    def on_validate(self, rvs_file):
        print('Fuck the BAB')
    
    def summary(self):
        return self.folder.summary()
