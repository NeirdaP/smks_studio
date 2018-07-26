

import datetime
import time

from kabaret import flow

from .card import Card



class GotoCardAction(flow.Action):

    _sprint_card = flow.Parent()

    def needs_dialog(self):
        return self._sprint_card.card.get() is None

    def get_buttons(self):
        return ['Looks like there is not Card set here :/']

    def run(self, button):
        card = self._sprint_card.card.get()
        if card is None:
            return
        return self.get_result(goto=card.oid())


class SprintCard(flow.Object):

    goto_card = flow.Child(GotoCardAction)
    card = flow.Connection(Card)# TODO: FIX KABARET SO THIS WORKS: .watched()
    effort = flow.Computed(0)
    comments = flow.Param('').ui(editor='textarea')

    with flow.group('Infos'):
        added_to_sprint = flow.Param(0).ui(editor='datetime', editable=False)

    def init(self):
        self.added_to_sprint.set(time.time())

    def child_value_changed(self, child_value):
        # TODO: FIX KABARET SO THIS WORKS !
        if child_value is self.card:
            self.effort.touch()

    def compute_child_value(self, child_value):
        if child_value is self.effort:
            effort = 0
            card = self.card.get()
            if card is not None:
                effort = card.get_effort()
            self.effort.set(effort)

class AddCardToSprintAction(flow.ConnectAction):

    _sprint_cards = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            return None
        is_cards = [ isinstance(o, Card) for o in objects ]
        if False in is_cards:
            return None

        nb = len(objects)
        if nb == 1:
            return 'Add this Card here ?'
        else:
            return 'Add %i Cards here ?' % (nb,)

    def run(self, objects, urls):
        self._sprint_cards.add_cards(objects)

class SprintCards(flow.Map):

    sprint = flow.Parent()

    _add_card_to_sprint = flow.Child(AddCardToSprintAction)

    @classmethod
    def mapped_type(cls):
        return SprintCard

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'By', 'With', '#Tasks', 'Title']

    def _fill_row_cells(self, row, item):
        card = item.card.get()
        if item is None:
            row.update(dict(
                Score='-',
                Weight='-',
                Epic='-',
                Type='-',
                Status='No Card Connected !',
                Title='-',
                By='-',
                With='-',
            ))
            row['#Tasks'] = '-'
        else:
            epic = card.epic.get()
            if epic is None:
                epic = ''
            row.update(dict(
                Score=card.score.get(),
                Weight=card.weight.get(),
                Epic=epic,
                Type=card.card_type.get(),
                Status=card.status.get(),
                Title=card.title.get(),
                By=card.creator.get(),
                With=', '.join(card.get_follower_names()),
            ))
            row['#Tasks'] = card.get_task_summary()

    def _fill_row_style(self, style, item, row):
        card = item.card.get()
        if card is None:
            return
        item = card
        if item.is_done():
            style['icon'] = ('icons.status', 'DONE')
        elif item.is_alive():
            style['icon'] = ('icons.status', 'WIP')
        elif item.is_ready():
            style['icon'] = ('icons.status', 'INV')
        else:
            style['icon'] = ('icons.status', 'NYS')

    def add_cards(self, cards):
        for card in cards:
            card_name = card.name()
            if self.has_mapped_name(card_name):
                continue
            sprint_card = self.add(card.name())
            sprint_card.init()
            sprint_card.card.set(card)

        self.touch()
        self.sprint.load.touch()

class Sprint(flow.Object):

    @classmethod
    def get_source_display(cls, oid):
        return 'Sprint '+oid.rsplit('/',1)[-1]

    load = flow.Computed('')
    cards = flow.Child(SprintCards).ui(sort_by='Score', sort_order='desc')

    with flow.group('Ressources'):
        max_effort = flow.IntParam(0).watched()
        support_effort = flow.IntParam(0).watched()
        prod_effort = flow.IntParam(0).watched()
        research_effort = flow.IntParam(0).watched()
        cards_max_effort = flow.Computed(0).watched()

    with flow.group('Dates'):
        start_date = flow.Param(0).ui(editor='date')
        end_date = flow.Param(0).ui(editor='date')

    def child_value_changed(self, child_value):
        if child_value in (
                self.max_effort,
                self.support_effort,
                self.prod_effort,
        ):
            self.cards_max_effort.touch()

        elif child_value is self.cards_max_effort:
            self.load.touch()

    def compute_child_value(self, child_value):
        if child_value is self.cards_max_effort:
            max = self.max_effort.get()
            support = self.support_effort.get()
            prod = self.prod_effort.get()
            research = self.research_effort.get()
            self.cards_max_effort.set(
                max - (support+prod+research)
            )

        elif child_value is self.load:
            max = self.cards_max_effort.get()
            if not max:
                load = ''
            else:
                load = '%.1f/%i'%(
                    self.get_total_cards_effort(), self.cards_max_effort.get()
                )
            self.load.set(load)

    def get_total_cards_effort(self):
        effort = 0
        for card in self.cards.mapped_items():
            effort += card.effort.get()
        return effort

class _SetDateAction(flow.Action):

    _value = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._value.set(self.get_value_to_set())

    def get_value_to_set(self):
        raise NotImplementedError()

class SetTodayAction(_SetDateAction):

    def get_value_to_set(self):
        return time.time()

class SetNextMondayAction(_SetDateAction):

    def get_value_to_set(self):
        today = datetime.date.today()
        monday = 0
        days_ahead = monday - today.weekday()
        if days_ahead <= 0:  # Target day already happened this week
            days_ahead += 7
        ts = time.time() + days_ahead*(60*60*24)
        return ts

class SetFONMAction(_SetDateAction):

    def get_value_to_set(self):
        raise NotImplementedError('j ai pas le time !')

class NewSprintStartDate(flow.values.Value):

    today = flow.Child(SetTodayAction)
    next_monday = flow.Child(SetNextMondayAction)
    first_of_next_month = flow.Child(SetFONMAction)

    @classmethod
    def default(cls):
        return time.time()

class NewSprintEndDate(flow.values.Value):

    today = flow.Child(SetTodayAction)

    @classmethod
    def default(cls):
        return time.time()

class CreateSprintAction(flow.Action):

    _sprints = flow.Parent()

    start_date = flow.Param(NewSprintStartDate.default(), NewSprintStartDate).ui(editor='date')
    end_date = flow.Param(NewSprintEndDate.default(), NewSprintEndDate).ui(editor='date')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Enter Sprint dates and click Create.')
        return ['Create']

    def run(self, button):
        start = self.start_date.get()
        end = self.end_date.get()
        self._sprints.do_create_sprint(start, end)

class Sprints(flow.Map):

    sprint_admin = flow.Parent()

    _last_sprint_id = flow.IntParam()

    create_sprint = flow.Child(CreateSprintAction)

    @classmethod
    def mapped_type(cls):
        return Sprint

    def columns(self):
        return ['Name', 'Start', 'End', 'Load']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Name=item.name(),
            Start=datetime.date.fromtimestamp(item.start_date.get()),
            End=datetime.date.fromtimestamp(item.end_date.get()),
            Load=item.load.get(),
        ))

    def _fill_row_style(self, style, item, row):
        curr = self.sprint_admin.current.get()
        if item is curr:
            style['icon'] = ('icons.status', 'WIP')
        else:
            style['icon'] = ('icons.status', 'NONE')

    def make_unique_sprint_id(self):
        last_id = self._last_sprint_id.get()
        self._last_sprint_id.incr()
        next_id = self._last_sprint_id.get()
        if next_id-1 > last_id:
            return self.make_unique_sprint_id()
        return next_id

    def do_create_sprint(self, start_date, end_date):
        sprint_id = self.make_unique_sprint_id()
        sprint = self.add('S%i'%(sprint_id,))

        sprint.start_date.set(start_date)
        sprint.end_date.set(end_date)

        self.touch()
        return sprint

class SprintsGroup(flow.Object):

    current = flow.Connection(Sprint)
    sprints = flow.Child(Sprints).ui(sort_by='Start', sort_order='desc')
