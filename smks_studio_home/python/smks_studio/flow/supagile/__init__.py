'''


    SupAgile

    A Workflow to manage Research/Dev/Prod/Support in Agile style


    TO IMPLEMENT:
        Automate begun_date and finished_date on status change

        Replace "Open Cards" view with "Current Sprint"

        Drop action of a Card on a Card -> mark as duplicate and set Cancelled:
            -> add a ref in the Card comments like "Duplicate of @/path/to/other/card

        Voting System Management in admin:
            -> set points to everyone
            -> add/remove points to everyone

        Task Status affects Cards progress:
            -> Task watches its status and update Card progress (% done)

        Sprint Management in Admin:
            -> sprint list + current sprint
            -> a sprint contains SprintItem with ref to a card.


        CANCELLED:
        # Period/Goal management in Admin:
        #     -> declare a current period (start+end dates) with per Epic percentage goal
        #     -> Show a report of current period somewhere with actual vs goals bar graphs (replace "Open Cards"?)
        #     -> use Card's start/end date in a timeline (export timeline as report ?)

        Activity Log with mailling:
            -> watch cards values, add to global activity log
            -> the log has a ref to the card and uses it to mail the event to creator and followers

        Add a "User Cards" view in each user, the home's "Browse My Card" goes to current user's

'''

import getpass

from kabaret import flow

from .team import Team
from .epic import Epics
from .sprint import SprintsGroup
from .card import AllCardsGroup, MyCardsGroup, CreateCardAction


class Admin(flow.Object):

    ICON = ('icons.gui', 'settings')

    epics = flow.Child(Epics)
    sprint = flow.Child(SprintsGroup)
    team = flow.Child(Team)

    def get_current_user_login(self):
        login = getpass.getuser()
        if not self.team.has_mapped_name(login):
            raise Exception('!!! CURRENT USER (%r) IS NOT IN THE TEAM !!!' % (login,))
        return login

    def get_current_user(self):
        login = self.get_current_user_login()
        return self.team.get_mapped(login)

    def get_current_user_voting_points(self):
        return self.get_current_user().voting_points.get()

    def consume_current_user_voting_point(self):
        user = self.get_current_user()
        if user.voting_points.get() > 0:
            user.voting_points.decr()
            return True
        else:
            return False

class BrowseAllCardsAction(flow.Action):

    ICON = ('icons.gui', 'star-1')

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._parent.all_cards.oid())

class BrowseMyCardsAction(flow.Action):

    ICON = ('icons.gui', 'home')

    _parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._parent.my_cards.oid())


from . report import test_report
class Supagile(flow.Object):

    create_new_card = flow.Child(CreateCardAction)
    #open_cards = flow.Child(OpenCardsView)
    report = flow.Param(test_report).ui(editor='textarea', html=True, default_height=200)
    all_cards = flow.Child(AllCardsGroup).ui(hidden=True)
    browse_all_cards = flow.Child(BrowseAllCardsAction)
    my_cards = flow.Child(MyCardsGroup).ui(hidden=True)
    browse_my_cards = flow.Child(BrowseMyCardsAction)
    admin = flow.Child(Admin)


