
# lib imports
import os

import kabaret.flow2 as flow

# smks_studio.flow.organ imports
from ..action.edit_action import EditAction, TextEditorsAction
from ..action.maya import MayaEdit, MayaEnv2015
from ..action.max import MaxEdit
from ..action.resolve import ResolveEdit
from ..action.nuke import NukeEdit
from ..action.natron import NatronEdit
from ..file.browsing.browser import PDPlayer

class OpenEmptyMayaAction(MayaEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]
    
    def _get_child_env(self, button):
        '''Overridden to not use any context node'''
        env = MayaEnv2015(os.environ.copy())
        #context_node = self._get_maya_context_node()
        #env.set_context_oid(context_node.oid())
        return env.get_env()

class OpenEmptyMaxAction(MaxEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]
    
#    def _get_child_env(self, button):
#        '''Overridden to not use any context node'''
#        env = MayaEnv2015(os.environ.copy())
#        #context_node = self._get_maya_context_node()
#        #env.set_context_oid(context_node.oid())
#        return env.get_env()

class OpenEmptyNukeAction(NukeEdit):
    
    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

class OpenEmptyNatronAction(NatronEdit):
    
    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

class OpenEmpytPDPlayer(PDPlayer):
    
    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

class OpenEmptyResolveAction(ResolveEdit):
    
    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]
        
class OpenTextEditorAction(TextEditorsAction):

    def _get_edited_path(self, button):
        return ''

class _NoArgExecution(EditAction):

    EXE = None
    def _get_executable(self, button):
        return self.EXE

    def _get_command_args(self, button):
        return [self._get_executable(button)]
    
class OpenSmedgeAction(_NoArgExecution):
    
    ICON = 'smedge'
    EXE = r'I:\bin\Smedge3\SmedgeGui.exe'
    
class OpenPhotoshopAction(_NoArgExecution):
    
    ICON = 'photoshop'
    EXES = (
        r'D:\Adobe\Adobe Photoshop CS6 (64 Bit)\Photoshop.exe',
        r'D:\Adobe\Adobe Photoshop CS5 (64 Bit)\Photoshop.exe',
    )

    def _get_executable(self, button):
        for p in self.EXES:
            if os.path.exists(p):
                return p
        raise ValueError('Could not find any of %r to execute' % (self.EXES,))

class OpenGuerillaAction(_NoArgExecution):
    
    ICON = 'guerilla'
    EXES = (
        r'I:\bin\GuerillaRender\guerilla.exe',
    )
    
    def _get_executable(self, button):
        for p in self.EXES:
            if os.path.exists(p):
                return p
        raise ValueError('Could not find any of %r to execute' % (self.EXES,))
    
class Launchers(flow.Object):
    
    maya = flow.Child(OpenEmptyMayaAction).ui(group='3D')
    max = flow.Child(OpenEmptyMaxAction).ui(group='3D')
    guerilla = flow.Child(OpenGuerillaAction).ui(group='3D')
    
    nuke = flow.Child(OpenEmptyNukeAction).ui(group='Comp')
    natron = flow.Child(OpenEmptyNatronAction).ui(group='Comp')
    pd_player = flow.Child(OpenEmpytPDPlayer).ui(group='2D')
    photoshop = flow.Child(OpenPhotoshopAction).ui(group='2D')
    
    resolve = flow.Child(OpenEmptyResolveAction).ui(group='Edit')
    
    text_editor = flow.Child(OpenTextEditorAction).ui(group='Text')
    
    smedge = flow.Child(OpenSmedgeAction).ui(group='Others')
