'''


    SupAgile

    A Workflow to manage Research/Dev/Prod/Support in Agile style


    TO IMPLEMENT:
        Automate begun_date and finished_date on Card status change

        Add weighting action on Card, warn it user is not Dev.
        
        Add a read only dev to Task, and an action to set current user as dev (confirme if already set)

        Drop action of a Card on a Card -> mark as duplicate and set Cancelled:
            -> add a ref in the Card comments like "Duplicate of @/path/to/other/card

        Voting System Management in admin:
            -> set points to everyone

        Task Status affects Cards progress:
            -> Task watches its status and update Card progress (% done)


        Activity Log with mailling:
            -> watch cards values, add to global activity log
            -> the log has a ref to the card and uses it to mail the event to creator and followers

        Add a "User Cards" view in each user

        Add Sprint Actions:
            add all unfinished Cards from current Sprint

        Add Export group in admin, + actions to export cvs and json.

'''


from kabaret import flow

from .team import TeamGroup
from .epic import Epics
from .sprint import SprintsGroup
from .card import AllCardsGroup, OpenCardsView, CreateCardAction


class Admin(flow.Object):

    ICON = ('icons.gui', 'settings')

    sprints = flow.Child(SprintsGroup)
    epics = flow.Child(Epics)
    team = flow.Child(TeamGroup)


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

class BrowseOpenCardsAction(flow.Action):

    ICON = ('icons.gui', 'home')

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._parent.open_cards.oid())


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
    open_cards = flow.Child(OpenCardsView).ui(hidden=True)
    browse_open_cards = flow.Child(BrowseOpenCardsAction)

    #sep4 = flow.Separator()
    admin = flow.Child(Admin)


