# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksAction


class GotoCaseAction(SmksAction):
    '''
    Subclass this Action to provide case access to your asset.
        - Configure the class attributes:
            CASE_TYPE_NAME: string used in messages and logs
            CASE_TYPE:      string (name of film used for the case)
            CASE_CATEGORY:  string (name of the sequence for the case)
            
        - Implement the _get_asset() method (return a smks_studio.flow.project.asset.asset.Asset)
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
        self.ensure_case_casting(case)
        self.ensure_case_lighting(case)
        return case.oid()


    def get_existing_case(self):
        asset = self._get_asset()
        asset_name = asset.name()
        project = self.root().project()


    def create_case(self):
        asset = self._get_asset()
        asset_name = asset.name()
        project = self.root().project()


class GotoWorkCaseAction(GotoCaseAction):
    
    CASE_TYPE_NAME = 'Work'
    CASE_TYPE = 'WCases'


class GotoUseCaseAction(GotoCaseAction):
    
    CASE_TYPE_NAME = 'Use'
    CASE_TYPE = 'UCases'
