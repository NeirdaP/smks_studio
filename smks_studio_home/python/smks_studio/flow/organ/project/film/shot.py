"""
Shot Module
"""
# lib imports
import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from kabaret import flow as flow
from smks_studio.flow.common.file.versioning import PublishFilesAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.user import UserType
from smks_studio.flow.organ.project.bank.asset import DepartmentsChoices


from smks_studio.flow.common.file.cloning import CloneAction

from smks_studio.flow.organ.project.casting import Casting
from .anim import Anim, RumbaAnim
from .anim_bake import AnimBake, RumbaBake
from .lighting import Lighting
from .fxs import Fxs
from .crowd_shot_sim import CrowdShotSimMap
from .crowd_polish import CrowdPolish
from .crowd_for_lighting import CrowdForLighting
from .comp import Comp
from .print_compo import PrintComp
from .polish import Polish

from .shot_summaries import Summaries

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction

from smks_studio.utils.flow_utils import SyncWithDiskAction, ActionMirror


class Montage(SmksObject):

    _shot = flow.Parent()

    ICON = 'edit'

    index = flow.Param(0).ui(hidden=True)
    first = flow.Param(1)
    fade_in = flow.Param(0).ui(hidden=True)
    last = flow.Param(100)
    fade_out = flow.Param(0).ui(hidden=True)
    nb_frames = flow.Computed()
    with flow.group("simulation"):
        simulation_preroll = flow.Param(None)
    
    def child_value_changed(self, child_value):
        if child_value in (self.first, self.last):
            self.nb_frames.touch()
            return
        super(Montage, self).child_value_changed(child_value)
            
    def compute_child_value(self, child_value):
        if child_value is self.nb_frames:
            self.nb_frames.set(self.get_nb_frames())
            
    def get_nb_frames(self):
        return int(self.last.get() or 0)-int(self.first.get() or 0)+1

    def get_scene_range(self):
        first = self._shot.get_settings().global_settings.shots_start_frame.get()
        if first is None:
            first = self.first.get()
            last = self.last.get()
        else:
            last = first + self.nb_frames.get() - 1
        return first, last

    def get_range_with_preroll(self):
        first, last = self.get_scene_range()
        preroll = self.simulation_preroll.get()
        if not preroll:
            preroll = self._shot.get_settings().global_settings.simulation_preroll.get()
        return first-preroll, last

    def set_scene_range(self, first, last):
        start_frame = self._shot.get_settings().global_settings.shots_start_frame.get()
        if start_frame:
            first = first - start_frame
            last = last - start_frame
        self.first.set(first)
        self.last.set(last)


class ImageSourceFolder(Browser):
    
    sources = flow.Parent()
    
    def get_root_path(self):
        return self.sources.path()+'/'+self.name()


class RemoveThisShotAction(SmksAction):

    SHOW_IN_PARENT_INLINE = False
    USER_RESTRICTION = UserType.LEAD_ARTIST

    _shot = flow.Parent()
    _shots = flow.Parent(2)
    
    confirm = flow.Param('')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.confirm.set('')
        self.message.set('NO UNDO!, please confirm by entering "CONFIRM" in the confirm field.')
        return ['Ok', 'Cancel']
        
    def run(self, button):
        if button == 'Cancel':
            return self.get_result(close=True)
        
        if self.confirm.get() != 'CONFIRM':
            self.message.set('Please enter "CONFIRM" in the confirm field!')
            self.confirm.set('')
            return self.get_result(close=False)
        
        if button == 'Ok':
            shots = self._shots  # store it because the relation will no longer be valid after remove!
            shots.remove(self._shot.name())
            shots.touch()


class GenericShot(SmksObject, FolderMixin):
    """
    Base class for Shot object
    """
    ICON = 'shot'

    sequence = flow.Parent(2).ui(hidden=True)


    explore = flow.Child(ExploreEditAction).ui(hidden=True)
    montage = flow.Child(Montage)

    # status = flow.Child(Status)
    casting = flow.Child(Casting).ui(sort_by="name")

    with flow.group("Tech"):
        remove_shot = flow.Child(RemoveThisShotAction).ui(hidden=True)

    def get_task_file_prefix(self):
        seq = self.sequence
        film = seq.film

        shot_name = self.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name + '_' + seq_name + '_' + shot_name + '-'

    def get_settings(self):
        return self.sequence.film.settings

    def get_casting_extra_files(self, department=None):
        extra_files = dict()

        try:
            self.casting
        except AttributeError:
            return extra_files

        for casting_item in self.casting.mapped_items():
            asset = casting_item.asset.get()
            extra_files[casting_item.namespace.get()+'_EXTRA'] = asset.get_extra_files(department)
            shading_scene = asset.shad_render.shading_scene
            if department == DepartmentsChoices.LIGHTING and os.path.exists(shading_scene.path()):
                extra_files[casting_item.namespace.get() + '_SHADING'] = [shading_scene.filename.get()]
        return extra_files

    def get_casting(self):
        casting = self.casting
        force_usable = casting.force_usable.get()

        result = []
        for casting_item in casting.mapped_items():
            if not force_usable and not casting_item.get_usable():
                continue
            result.append(casting_item)
        return result

    def set_casting(self, casting):
        self.casting.add_casting(casting)

    def get_montage(self):
        return self.montage

    def set_montage(self, montage):
        self.montage.first.set(montage.first.get())
        self.montage.last.set(montage.last.get())

    def get_scene_range(self):
        return self.montage.get_scene_range()

    def get_range_with_preroll(self):
        return self.montage.get_range_with_preroll()


class PublishAllAction(PublishFilesAction):

    _shot = flow.Parent()

    def files(self):
        shot = self._shot
        return [
            shot.anim.scene,
            shot.bake.archive,
            shot.bake.scene,
            shot.lighting.scene,
            shot.comp.script,
            shot.polish.script,
        ]


class GrabAction(CloneAction):

    _shot = flow.Parent()
    from_shot = flow.Connection()

    def files(self, shot):
        sources = [
            shot.anim.scene,
            shot.bake.archive,
            shot.bake.scene,
            shot.lighting.scene,
            shot.lighting.casting_stage,
            shot.lighting.stage,
            shot.comp.script,
            shot.polish.script,
        ]
        for cfx in shot.fx.cloth_fx.cloth_fx_map.mapped_items():
            sources.append(cfx.for_cfx)
            sources.append(cfx.cfx)
            sources.append(cfx.cfx_export)
        return sources

    def sources(self):
        return self.files(self.from_shot.get())

    def destinations(self):
        return self.files(self._shot)

    def replacements(self):
        """
        :return: list of tuple (original_text, replacing_text) which define which replacements should be processed
        """
        # \\\\\\\\ = \\\\ as regex string then = \\ when interpreted in regex
        source = self.from_shot.get()
        destination = self._shot

        replacements =  [
            (source.path_dirname().replace('\\', '(\\\\\\\\|/)'), destination.path_dirname().replace('\\', '/')),
            ("(?<![a-zA-Z])%s(?![a-zA-Z])" % source.anim.scene.shot_basename(), destination.anim.scene.shot_basename()),
            ("(?<![a-zA-Z])" + source.name() + "(?![a-zA-Z])", destination.name())
        ]
        if source.root().project() != destination.root().project():
            replacements.append(("(?<![a-zA-Z])"+source.root().project().name()+"(?![a-zA-Z])",
                                 destination.root().project().name()))
        return replacements

    def run(self, button):
        if button != self.CANCEL:
            if not self.from_shot.get():
                self.status.set("Status:\n" + "<font color='orange'>Please set a shot from which we should grab</font>")
                return self.get_result(close=False)

        source = self.from_shot.get()
        destination = self._shot

        source_cfxs = source.fx.cloth_fx.cloth_fx_map.mapped_items()
        destination_cfxs = destination.fx.cloth_fx.cloth_fx_map
        for cfx in source_cfxs:
            if not destination_cfxs.has_mapped_name(cfx.name()):
                destination_cfxs.add(cfx.name())

        result = super(GrabAction, self).run(button)
        if not result or result.get('close', True):

            destination.set_montage(source.montage)
            try:
                destination.set_casting(source.casting)
            except:
                pass
        return result

class OpenAnimMirrorAction(ActionMirror):

    _shot = flow.Parent()

    def __init__(self, parent, name):
        super(OpenAnimMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._shot.anim.open_anim)


class OpenLightingMirrorAction(ActionMirror):

    _shot = flow.Parent()

    def __init__(self, parent, name):
        super(OpenLightingMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._shot.lighting.open_lighting)


class OpenCompMirrorAction(ActionMirror):
    _shot = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCompMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._shot.comp.open_comp)


class OpenPolishMirrorAction(ActionMirror):

    _shot = flow.Parent()

    def __init__(self, parent, name):
        super(OpenPolishMirrorAction, self).__init__(parent, name)
        self.set_mirrored_action(self._shot.polish.open_polish)


class CrowdShot(SmksObject, FolderMixin):
    """
    Crowd Object for shots
    Contains:
    - Crowd Simulations (smks_studio.flow.organ.project.bank.crowd_shot_sim.CrowdShotSimMap)
    - Crowd Polish (smks_studio.flow.organ.project.bank.crowd_polish.CrowdPolish)
    - Crowd For Lighting (smks_studio.flow.organ.project.bank.crowd_for_lighting.CrowdForLighting)
    """

    ICON = 'golaem'
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/crowd"

    _shot = flow.Parent()
    crowd_simulations = flow.Child(CrowdShotSimMap).ui(expanded=True)
    crowd_polish = flow.Child(CrowdPolish)
    crowd_for_lighting = flow.Child(CrowdForLighting)

    def __init__(self, parent, name):
        super(CrowdShot, self).__init__(parent, name)
        self.scene = self.crowd_polish

    def get_shot(self):
        return self._shot

    def get_crowd_caches_infos(self):
        """
        Gets the crowd caches infos of the shot
        returns a list, with a dict for each caches found
        :return: list(
                    dict(
                    "namespace": str, name of the shot where the cache is coming from
                    "cache": GolaemCacheFolder,
                    "layout": GolaemLayout))
        """
        caches = []
        for sim in self.crowd_simulations.mapped_items():
            caches.append({"namespace": self.get_shot().name(),
                           "cache": sim.crowd_cache,
                           "layout": sim.crowd_layout
                           })
        return caches

    def env_namespace(self):
        return "Crowd"

    def get_settings(self):
        return self._shot.get_settings()


class Shot(GenericShot):
    """
    Default Shot Object for Organ Project
    """

    summaries = flow.Child(Summaries)
    
    anim = flow.Child(Anim)
    bake = flow.Child(AnimBake)
    fx = flow.Child(Fxs)
    crowd = flow.Child(CrowdShot).ui(label="Crowd")
    lighting = flow.Child(Lighting)
    comp = flow.Child(Comp)
    polish = flow.Child(Polish)
    casting = flow.Child(Casting).ui(sort_by="name")

    # Maybe create an "Open scene group" by using with flow.group
    open_anim = flow.Child(OpenAnimMirrorAction).ui(hidden=True, label="Open Anim")
    open_lighting = flow.Child(OpenLightingMirrorAction).ui(hidden=True, label="Open Lighting")
    open_comp = flow.Child(OpenCompMirrorAction).ui(hidden=True, label="Open Comp")
    open_polish = flow.Child(OpenPolishMirrorAction).ui(hidden=True, label="Open Polish")

    src = flow.Child(ImageSourceFolder).ui(label='Sources Images')
    grab_from_shot = flow.Child(GrabAction).ui(hidden=True)
    publish_all = flow.Child(PublishAllAction).ui(hidden=True)


    def _sync_with_disk(self, logger, recursive=False):
        self.casting._sync_with_disk(logger, self.anim.scene.path())
        self.lighting._sync_with_disk(logger, recursive)
        self.comp._sync_with_disk(logger, recursive)
        self._sync_montage_from_anim(logger)
        self._sync_film_settings(logger)

    def _sync_montage_from_anim(self, logger):
        import re
        montage_pattern = re.compile("playbackOptions -min (\d+) -max (\d+)")
        if os.path.exists(self.anim.scene.path()):
            with open(self.anim.scene.path()) as fd:
                content = fd.read()
                match = montage_pattern.search(content)
                if not match:
                    logger("Cannot find montage info in maya for %r" % self.name())
                    return
                self.montage.first.set(int(match.group(1)))
                self.montage.last.set(int(match.group(2)))
        logger(" Sync Montage of", self.oid(), "done")

    def _sync_film_settings(self, logger):
        import re
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_maya_frame_rate

        resolution_pattern = re.compile("defaultResolution;\s+setAttr \".w\" (\d+);\s+setAttr \".h\" (\d+)")
        frame_rate_pattern = re.compile("currentUnit -l centimeter -a degree -t (\w+)")

        if os.path.exists(self.anim.scene.path()):
            with open(self.anim.scene.path()) as fd:
                content = fd.read()
                match = resolution_pattern.search(content)
                if not match:
                    logger("Cannot find resolution info in maya for %r" % self.name())
                    return
                self.sequence.film.settings.image.width.set(int(match.group(1)))
                self.sequence.film.settings.image.height.set(int(match.group(2)))
                match = frame_rate_pattern.search(content)
                if not match:
                    logger("Cannot find frame_rate info in maya for %r" % self.name())
                    return
                self.sequence.film.settings.image.frame_rate.set(get_maya_frame_rate(match.group(1)))
        logger(" Sync Settings of", self.oid(), "done")

    def object_from_path(self, path):
        result = self.lighting.object_from_path(path)
        if result:
            return result
        return super(Shot, self).object_from_path(path)

    def unit_test(self):
        print(self.anim.scene.path())
        print(self.bake.archive.path())
        print(self.lighting.scene.path())

    def get_film(self):
        """
        :rtype: smks_studio.flow.organ.project.film.Film
        """
        return self.sequence.film


class PrintShot(GenericShot):
    montage = flow.Child(Montage)
    summaries = flow.Child(Summaries)

    anim = flow.Child(Anim)
    bake = flow.Child(AnimBake)
    fx = flow.Child(Fxs)
    lighting = flow.Child(Lighting)
    pre_comp = flow.Child(Comp)
    comp = flow.Child(PrintComp)
    src = flow.Child(ImageSourceFolder).ui(label='Sources Images')

    casting = flow.Child(Casting).ui(sort_by="name")


class RumbaShot(GenericShot):
    montage = flow.Child(Montage)
    summaries = flow.Child(Summaries)

    anim = flow.Child(RumbaAnim)
    bake = flow.Child(RumbaBake)
    fx = flow.Child(Fxs)
    lighting = flow.Child(Lighting)
    comp = flow.Child(Comp)
    polish = flow.Child(Polish)
    casting = flow.Child(Casting).ui(sort_by="name")
    src = flow.Child(ImageSourceFolder).ui(label='Sources Images')


class CreateShotAction(SmksAction):

    ICON = 'add'

    _shots = flow.Parent()

    shot_name = flow.Param('P001')

    OK = 'Create'
    DEFAULT_MESSAGE = "Create a new Shot. Don't use special characters it can cause some problems"

    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()

        buttons = super(CreateShotAction, self).get_buttons()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating a shot !</b></orange>")
        return buttons
        
    def run(self, button):
        shot_name = str(self.shot_name.get()) # cannot use unicode in **kwargs :/
        if shot_name.lower() == 'layout':
            self.message.set('You cannot have a shot named %r' % (shot_name,))
            return self.get_result(close=False)
        
        new_shot = self._shots.add(shot_name)
        project = self.root().project()
        try:
            cam = project.banks.get_default_cam()
        except RuntimeError as e:
            self.message.set("Shot %r created.\n"
                             "<font color='orange'>WARNING: %s</font>" % (shot_name, str(e)))
            cam = None
        else:
            new_shot.casting.add_asset(cam)
            self.message.set('Shot %r created.' % (shot_name,))
        return self.get_result(goto=new_shot.oid(), close=cam is not None)


class CreateManyShots(flow.Action):
    
    ICON = 'add'
    
    _shots = flow.Parent()

    first = flow.Param(1).watched()
    last = flow.Param(1).watched()
    first_frame = flow.Param(1).watched()
    duration = flow.Param(100).watched()
    step = flow.Param(1).watched()
    prefix = flow.Param('P').watched()
    padding = flow.Param(3).watched()
    
    shot_names = flow.Computed()

    def allow_context(self, context):
        return True

    def child_value_changed(self, child_value):
        if child_value in (self.prefix, self.padding, self.first, self.last, self.step):
            self.shot_names.touch()
            
    def _compute_shot_names(self):
        try:
            first = int(self.first.get())
            last = int(self.last.get())
            step = int(self.step.get())
            padding = int(self.padding.get())
        except:
            raise ValueError('Could not get first, last, step and/or padding, please use integers!')
        prefix = self.prefix.get()
        return [
            str('%s%s' % (prefix, str(i).zfill(padding)))  # !!! str() because cannot use unicode in **kwargs :/
            for i in range(first, last+1, step)
        ]
    
    def compute_child_value(self, child_value):
        if child_value is self.shot_names:
            self.update_shot_names()
        else:
            super(CreateManyShots, self).compute_child_value(child_value)
    
    def update_shot_names(self):
        MAX_LEN = 100
        names = ', '.join(self._compute_shot_names())
        try:
            names[MAX_LEN]
        except IndexError:
            pass
        else:
            names = names[:MAX_LEN]+'...'
        self.shot_names.set(names)

    def get_buttons(self):
        self.message.set("BE-FUCKING-WARE, I WONT CLEAN UP YOUR MESS!!! "
                         "Don't use special characters in shot names it can cause some problems")
        self.update_shot_names()
        return ['Create Shots']
    
    def run(self, button):
        existing = set(self._shots.mapped_names())
        project = self.root().project()
        first, last, duration = self.first_frame.get(), 0, self.duration.get()
        try:
            cam = project.banks.get_default_cam()
        except RuntimeError as e:
            self.message.set("<font color='orange'>WARNING: %s</font>" % str(e))
            cam = None
        for name in self._compute_shot_names():
            if name in existing:
                self.message.set('Skipping existing shot %r' % (name,))
                continue
            try:
                new_shot = self._shots.add(name)
            except Exception as err:
                self.message.set('Error creating shot %r: %s' % (name, err))
                raise
            else:
                if cam:
                    new_shot.casting.add_asset(cam)
                last = first + duration
                new_shot.montage.first.set(first)
                new_shot.montage.last.set(last)
                first = last + 1
                self.message.set('Shot %r created.' % (name,))

        self._shots.touch()
        return self.get_result(close=cam is not None)


class _CrossProjectShotRef_(Shot.ref_type()):

    def _assert_source_compatible(self, object):
        pass

    def _validate_source_object(self, source_object):
        import inspect
        if self.SOURCE_TYPE.__name__ in [_class.__name__ for _class in inspect.getmro(source_object.__class__)]:
            return source_object
        raise flow.values.RefSourceTypeError(
            'This is not a %s' % (self.SOURCE_TYPE.__name__,))

    def set(self, new_source_object):
        source_object = self.get()
        if source_object:
            source_object._mng.remove_ref(self)
        super(flow.values.Ref, self).set(None)
        super(_CrossProjectShotRef_, self).set(new_source_object)

    def get(self):
        if self.source_object is None:
            source_oid = self.get_source_oid()
            if source_oid is None:
                return None
            try:
                self.source_object = self.root().session().get_actor('Flow').get_object(source_oid)
            except (AttributeError, KeyError) as e:
                logging.getLogger("kabaret.smks_studio").debug("Error when getting %s: %s" % (source_oid, e))
        return self.source_object


GrabAction.from_shot.related_type = _CrossProjectShotRef_


class Shots(SmksMap, FolderMixin):

    ICON = 'shot'
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/plans"

    sequence = flow.Parent()

    create_shot = flow.Child(CreateShotAction)
    create_many_shots = flow.Child(CreateManyShots)
    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Shot

    def add(self, shot_name, object_type=None):
        shot = super(Shots, self).add(shot_name, object_type)
        shot.montage.index.set(len(self))
        return shot

    def path_basename(self):
        return ''

    def _sync_with_disk(self, logger, recursive=False):
        import os

        path = self.path()
        folders = [
            name for name in
            os.listdir(path)
            if (
                name
                and '-' not in name
                and '.' not in name
                and name not in ('layout', )
                and os.path.isdir(path + '/' + name)
            )
        ]
        for name in sorted(folders):
            if name not in self.mapped_names():
                logger('Adding Shot', self.oid(), name)
                self.create_shot.shot_name.set(name)
                self.create_shot.run(None)
            else:
                logger(' skipping creation of', self.oid(), name, '(already exists)')
            if recursive:
                shot = self.get_mapped(name)
                shot._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid(), '(recursive=%r)' % (recursive,))


class PrintShots(Shots):

    @classmethod
    def mapped_type(cls):
        return PrintShot

    def add(self, shot_name, object_type=None):
        new_shot = super(PrintShots, self).add(shot_name, object_type)
        new_shot.montage.last.set(new_shot.montage.first.get() + 1)
        return new_shot


class RumbaShots(Shots):
    @classmethod
    def mapped_type(cls):
        return RumbaShot
