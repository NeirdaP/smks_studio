# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction


class GotoCaseAction(SmksAction):
    '''
    Subclass this Action to provide case access to your assets.
        - Configure the class attributes:
            CASE_TYPE_NAME: string used in messages and logs
            CASE_TYPE:      string (name of film used for the case)
            CASE_CATEGORY:  string (name of the sequence for the case)
            
        - Implement the _get_asset() method (return a smks_studio.flow.project.bank.asset.Asset)
        - override the _get_log() if needed (return an objectslib like smks_studio.flow.organ.event_log.EventLog)
    
    Two pre-typed actions are available:
        GotoWorkCaseAction and GotoUseCaseAction
    '''
    CASE_TYPE_NAME = 'Some'
    CASE_TYPE = 'Cases'
    CASE_CATEGORY = None

    CANCEL, OK = 'Cancel', 'Go'
    
    def _get_asset(self):
        raise NotImplementedError(self)

    def action_brief(self):
        return "Go to the corresponding Case Shot to work this asset in the animation context\n" \
               "(If it does not exist yet, it will create %s/%s/%s)" \
               % (self.CASE_TYPE, self.CASE_CATEGORY, self._get_asset().name())
    
    def _get_log(self):
        return None
        
    def _log(self, event, message):
        log = self._get_log()
        if log is not None:
            log.add_entry(event, message)
            
    def _case_category(self):
        return self.CASE_CATEGORY or self._get_asset().asset_type_name()
        
    def get_buttons(self):
        if self.get_existing_case() is not None:
            return super(GotoCaseAction, self).get_buttons()
        else:
            self.message.set('The %s Case does not exists.\nCreate it ?' % (self.CASE_TYPE_NAME,))
            return [self.CANCEL, self.OK]

    def needs_dialog(self):
        if self.get_existing_case() is not None:
            return False
        else:
            return True
    
    def run(self, button):
        if button is None:
            return self.get_result(close=True, goto=self.get_goto_case_oid())
        
        if button != self.OK:
            return self.get_result(close=True)
        
        self.create_case()
        return self.get_result(close=True, goto=self.get_goto_case_oid())
    
    def get_goto_case_oid(self):
        case = self.get_existing_case()
        if case is None:
            return self.root().project().oid()
        return case.oid()

    def ensure_case_casting(self, shot):
        asset = self._get_asset()
        if all((item.asset.get() != asset for item in shot.casting.mapped_items())):
            shot.casting.force_usable.set(True)
            shot.casting.add_asset(asset)

    @classmethod
    def ensure_case_lighting(cls, shot):
        if not shot.lighting.scene.exists.get():
            shot.lighting.on_validate_options.submit_render.set(False)
            shot.comp.on_validate_options.submit_render.set(False)
            shot.anim.initialize.submit_for_workcase()

    def get_existing_case(self):
        asset = self._get_asset()
        asset_name = asset.name()
        project = self.root().project()
        
        if asset.bank.is_film_bank():
            film = asset.bank.get_film()
        else:
            try:
                film = project.films.get_mapped(self.CASE_TYPE)
            except flow.MappedNameError:
                return None
        
        try:
            seq = film.sequences.get_mapped(self._case_category())
        except flow.MappedNameError:
            return None

        try:
            shot = seq.shots.get_mapped(asset_name)
        except flow.MappedNameError:
            return None

        self.ensure_case_casting(shot)
        self.ensure_case_lighting(shot)
        return shot
        
    def create_case(self):
        from ..project.film import Film
        self._log('Event', 'Creating %s Case' % (self.CASE_TYPE_NAME,))

        asset = self._get_asset()
        asset_name = asset.name()
        project = self.root().project()
        
        if asset.bank.is_film_bank():
            film = asset.bank.get_film()
        else:
            try:
                film = project.films.get_mapped(self.CASE_TYPE)
            except flow.MappedNameError:
                film = project.films.add(self.CASE_TYPE, Film)
        
        try:
            seq = film.sequences.get_mapped(self._case_category())
        except flow.MappedNameError:
            seq = film.sequences.add(self._case_category())
        
        try:
            shot = seq.shots.get_mapped(asset_name)
        except flow.MappedNameError:
            shot = seq.shots.add(asset_name)
            self._log('Event', '%s Case Created' % (self.CASE_TYPE_NAME,))
            shot.casting.force_usable.set(True)
            shot.casting.add_asset(asset)
            
            cam = project.banks.default_cam.get()
            if cam is not None:
                shot.casting.add_asset(cam)
            else:
                self._log('Event', '%s adding Cam to case, default cam not configured in bank %r ' % (self.CASE_TYPE_NAME, asset.bank.oid()))
            shot.montage.first.set(1)
            shot.montage.last.set(1)
        return shot


class GotoWorkCaseAction(GotoCaseAction):
    
    CASE_TYPE_NAME = 'Work'
    CASE_TYPE = 'WCases'


class GotoUseCaseAction(GotoCaseAction):
    
    CASE_TYPE_NAME = 'Use'
    CASE_TYPE = 'UCases'
