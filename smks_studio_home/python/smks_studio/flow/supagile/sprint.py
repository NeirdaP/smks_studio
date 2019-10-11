
import os
import json
import datetime
import time

from kabaret import flow

from . import utils
from .card import Card





class AddCardToSprintAction(flow.ConnectAction):

    ICON = ('icons.gui', 'plus-sign-in-a-black-circle')

    _sprint_cards = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            return None

        sprint_name = self._sprint_cards.sprint.name()

        needs_add = 0
        for card in objects:
            if not isinstance(card, Card):
                return None
            if not card.has_sprint(sprint_name):
                needs_add += 1

        if not needs_add:
            return None

        nb = len(objects)
        if nb == 1:
            return 'Add this Card here ?'
        else:
            return 'Add %i Cards here ?' % (needs_add,)

    def run(self, objects, urls):
        self._sprint_cards.add_cards(objects)

class WarnDropAction(flow.ConnectAction):

    ICON = ('icons.status', 'WARN')

    _sprint_cards = flow.Parent()

    def accept_label(self, objects, urls):
        if self._sprint_cards.sprint.is_started():
            return '! WARNING ! You are about to edit Cards in an already started Sprint !'

    def run(self, objects, urls):
        return

class CancelDropAction(flow.ConnectAction):

    ICON = ('icons.gui', 'circle-shape-outline')

    _sprint_cards = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            return None

        # multi drop always require a confirmation:
        if len(objects) > 1:
            return 'Cancel'

        # removing always require a confirmation:
        sprint_name = self._sprint_cards.sprint.name()
        for card in objects:
            if not isinstance(card, Card):
                return None
            if card.has_sprint(sprint_name):
                return 'Cancel'

        return None

    def run(self, objects, urls):
        return

class RemoveCardFromSprintAction(flow.ConnectAction):

    ICON = ('icons.gui', 'remove-button')

    _sprint_cards = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            return None

        sprint_name = self._sprint_cards.sprint.name()
        needs_remove = 0
        for card in objects:
            if not isinstance(card, Card):
                return None
            if card.has_sprint(sprint_name):
                needs_remove += 1
        if not needs_remove:
            return None

        is_cards = [isinstance(o, Card) for o in objects]
        if False in is_cards:
            return None

        nb = len(objects)
        if nb == 1:
            return 'Remove Card from here ?'
        else:
            return 'Remove %i Cards from here ?' % (needs_remove,)

    def run(self, objects, urls):
        self._sprint_cards.remove_cards(objects)




class SprintCards(flow.DynamicMap):

    sprint = flow.Parent()

    _add_card_to_sprint = flow.Child(AddCardToSprintAction)
    _remove_card = flow.Child(RemoveCardFromSprintAction)
    _cancel_drop = flow.Child(CancelDropAction)
    _warn_drop = flow.Child(WarnDropAction)

    @classmethod
    def mapped_type(cls):
        return Card

    def _all_cards(self):
        return self.root().project().all_cards.cards

    def mapped_names(self, page_num=0, page_size=None):
        sprint_name = self.sprint.name()
        all_cards = self._all_cards()
        return [
            i.name()
            for i in all_cards.mapped_items(page_num, page_size)
            if i.has_sprint(sprint_name)
        ]

    def get_mapped(self, name):
        return self._all_cards().get_mapped(name)

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'By', 'With', '#Tasks', 'Title']

    def _fill_row_cells(self, row, card):
        row.update(dict(
            Score=card.score.get(),
            Weight=card.weight.get(),
            Epic=card.epic.get() or '',
            Type=card.card_type.get(),
            Status=card.status.get(),
            Title=card.title.get(),
            By=card.creator.get(),
            With=', '.join(card.get_follower_names()),
        ))
        row['#Tasks'] = card.get_task_summary()

    def _fill_row_style(self, style, item, row):
        if item.is_done():
            style['icon'] = ('icons.status', 'DONE')
        elif item.is_alive():
            style['icon'] = ('icons.status', 'WIP')
        elif item.is_ready():
            style['icon'] = ('icons.status', 'INV')
        else:
            style['icon'] = ('icons.status', 'NYS')

    def add_cards(self, cards):
        sprint_name = self.sprint.name()
        timestamp = time.time()
        for card in cards:
            card.add_to_sprint(sprint_name, timestamp)
        self.touch()
        self.sprint.load.touch()

    def remove_cards(self, cards):
        sprint_name = self.sprint.name()
        for card in cards:
            card.remove_from_sprint(sprint_name)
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

    def to_dict(self, is_current=False):
        card_names = self.cards.mapped_names()
        return dict(
            max_effort=self.max_effort.get(),
            support_effort=self.support_effort.get(),
            prod_effort=self.prod_effort.get(),
            research_effort=self.research_effort.get(),
            cards=card_names,
            is_current=is_current,
        )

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
            effort += card.get_effort()
        return effort

    def is_started(self):
        return self.start_date.get() < time.time()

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

class ExportSprintsAction(utils.ExportAction):

    def _get_export_type(self):
        return 'Sprints'

    def _get_all_sprints(self):
        return self.root().project().admin.sprints.sprints

    def _get_current_sprint(self):
        return self.root().project().admin.sprints.current.get()

    def _get_data_to_save(self):
        all_sprints = self._get_all_sprints()
        current_sprint = self._get_current_sprint()
        sprints_dicts = []
        for sprint in all_sprints.mapped_items():
            is_current = sprint == current_sprint
            sprints_dicts.append(sprint.to_dict(is_current))

        return sprints_dicts

# class ExportSprintsAction(flow.Action):
#
#     filename = flow.Param().ui(editor='file_save')
#     overwrite = flow.BoolParam()
#
#     def needs_dialog(self):
#         return True
#
#     def get_buttons(self):
#         self.overwrite.set(False)
#         self.message.set('Enter the file to save.')
#         return ['Save JSON file']
#
#     def _get_all_sprints(self):
#         return self.root().project().admin.sprints.sprints
#
#     def _get_current_sprint(self):
#         return self.root().project().admin.sprints.current.get()
#
#     def run(self, button):
#         all_sprints = self._get_all_sprints()
#         current_sprint = self._get_current_sprint()
#         sprints_dicts = []
#         for sprint in all_sprints.mapped_items():
#             is_current = sprint == current_sprint
#             sprints_dicts.append(sprint.to_dict(is_current))
#
#         filename = self.filename.get()
#         if not filename.endswith('.json'):
#             filename += '.json'
#
#         if not self.overwrite.get() and os.path.exists(filename):
#             self.message.set('<font color=red>File %r Exists !!!</font>'%(filename,))
#             return self.get_result(close=False)
#         else:
#             dir = os.path.dirname(filename)
#             if not os.path.isdir(dir):
#                 os.makedirs(dir)
#
#         with open(filename, 'w') as fh:
#             json.dump(sprints_dicts, fh)
#
#         print "Sprints Export Done: ", filename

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

    ICON = ('icons.gui', 'folder-closed-black-shape')

    current = flow.Connection(Sprint)
    sprints = flow.Child(Sprints).ui(sort_by='Start', sort_order='desc')
