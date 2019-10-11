'''


    SupAgile

    A Workflow to manage Research/Dev/Prod/Support in Agile style


    TO IMPLEMENT:
        Automate begun_date and finished_date on Card status change

        Cards drop: set_needed/set_duplicate (done, but needs Kabaret ConnectAction support :/ )

        Create Needed Card from Card

        Task Status affects Cards progress:
            -> Task watches its status and update Card progress (% done)

        Activity Log with mailling:
            -> watch cards values, add to global activity log
            -> the log has a ref to the card and uses it to mail the event to creator and followers

        Add a "User Cards" view in each user

        Revamp Sprint "Effort" params with something similar but per Epic

        Add Sprint Actions:
            add all unfinished Cards from current Sprint
            create Sprint Task (given an epic, like Support, for epic with task but no cards)

        Add Export group in admin, + actions to export cvs and json.

        Add filter on Grooming page
'''


from kabaret import flow

from .team import TeamGroup, ExportTeamAction
from .epic import Epics
from .sprint import SprintsGroup, ExportSprintsAction
from .card import AllCardsGroup, CardsGroomingGroup, CreateCardAction, ExportCardsAction


class ExportGroup(flow.Object):

    ICON = ('icons.gui', 'share-symbol')

    export_cards = flow.Child(ExportCardsAction)
    export_spints = flow.Child(ExportSprintsAction)
    export_team = flow.Child(ExportTeamAction)

class Admin(flow.Object):

    ICON = ('icons.gui', 'settings')

    sprints = flow.Child(SprintsGroup)
    epics = flow.Child(Epics)
    team = flow.Child(TeamGroup)
    export = flow.Child(ExportGroup)

class BrowseAllCardsAction(flow.Action):

    ICON = ('icons.gui', 'star-1')

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._parent.all_cards.oid())

class ShowCurrentSprintAction(flow.Action):

    ICON = ('icons.gui', 'home')

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        sprint = self._parent.admin.sprints.current.get()
        if sprint is None:
            raise Exception('No current Sprint set :/')
        return self.get_result(goto=sprint.oid())

class GotoCardGroomingAction(flow.Action):

    ICON = ('icons.gui', 'home')

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._parent.card_grooming.oid())


from . report import test_report
class Supagile(flow.Object):

    #sep1 = flow.Separator()
    create_new_card = flow.Child(CreateCardAction)

    #sep2 = flow.Separator()
    report = flow.Param(test_report).ui(editor='textarea', html=True, default_height=200)
    show_current_sprint = flow.Child(ShowCurrentSprintAction)

    #sep3 = flow.Separator()

    #with flow.group('Cards'):
    all_cards = flow.Child(AllCardsGroup).ui(hidden=True)
    browse_all_cards = flow.Child(BrowseAllCardsAction)
    card_grooming = flow.Child(CardsGroomingGroup).ui(hidden=True)
    groom_cards = flow.Child(GotoCardGroomingAction)

    #sep4 = flow.Separator()
    admin = flow.Child(Admin)


