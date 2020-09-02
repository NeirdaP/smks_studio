"""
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
"""

raise Exception('OBSOLETE MODULE '+__name__)


from kabaret import flow

class Supagile(flow.Object):
    pass
