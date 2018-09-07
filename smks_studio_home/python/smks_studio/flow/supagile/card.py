
import os
import json
import traceback
import re
import datetime, time

from kabaret import flow

from . import utils
from .task import Tasks
from . import activity

class CardTypeValue(flow.values.ChoiceValue):

    FEAT_REQ = 'Feature Request'
    BUG_REP = 'Bug Report'
    RESEARCH = 'Research'
    POLISH = 'Poslish'
    OTHER = 'Other'

    CHOICES = [FEAT_REQ, BUG_REP, RESEARCH, POLISH, OTHER]

    @classmethod
    def default(cls):
        return cls.CHOICES[-1]

class _RestrictedChoiceEditAction(flow.ChoiceValueSelectAction):

    SHOW_IN_PARENT_INLINE = True
    NOT_ALLOWED_MESSAGE = 'Sorry, you are not allowed to edit this'

    def allowed(self):
        raise NotImplementedError()

    def get_buttons(self):
        if not self.allowed():
            self.message.set(self.NOT_ALLOWED_MESSAGE)
            return ['Alright']
        else:
            return super(_RestrictedChoiceEditAction, self).get_buttons()

    def run(self, button):
        if not self.allowed():
            return self.get_result(close=False)
        else:
            return super(_RestrictedChoiceEditAction, self).run(button)

class EditStatusAction(_RestrictedChoiceEditAction):

    NOT_ALLOWED_MESSAGE = 'Sorry, you are not allowed to edit Cards Epic'

    def allowed(self):
        return self.root().project().admin.team.current_user_can_edit_status()

class CardStatusValue(flow.values.ChoiceValue):

    CHOICES = [
        'Editing', 'To Weight',
        'Planned', 'In Progress', 'To Validate', 'Done',
        'Duplicate', 'Cancelled'
    ]

    edit = flow.Child(EditStatusAction)

    @classmethod
    def default(cls):
        return cls.CHOICES[0]


class EditWeightAction(_RestrictedChoiceEditAction):

    NOT_ALLOWED_MESSAGE = 'Sorry, you are not allowed to edit Cards Weight'

    def allowed(self):
        return self.root().project().admin.team.current_user_can_edit_weight()


class CardWeightValue(flow.values.ChoiceValue):

    CHOICES = ['Unknown', 'Light', 'Classic', 'Heavy', 'Whale', 'MotherShip', 'Gigantic (15)', 'WTF (20)']
    EFFORTS = {
        'Unknown': 0,
        'Light': .2,
        'Classic': .5,
        'Heavy': 2,
        'Whale': 5,
        'MotherShip': 10,
        'Gigantic (15)': 15,
        'WTF (20)': 20
    }

    edit = flow.Child(EditWeightAction)

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

    def to_effort(self):
        return self.EFFORTS.get(self.get(), .5)

class EditEpicAction(_RestrictedChoiceEditAction):

    NOT_ALLOWED_MESSAGE = 'Sorry, you are not allowed to edit Cards Epic'

    def allowed(self):
        return self.root().project().admin.team.current_user_can_edit_epic()


class CardEpicValue(flow.values.ChoiceValue):

    _card = flow.Parent()

    edit = flow.Child(EditWeightAction)

    @classmethod
    def default(cls):
        return None

    def choices(self):
        project = self.root().project()
        return project.admin.epics.get_epic_list()

class GotoReferencesAction(flow.Action):

    SHOW_IN_PARENT_INLINE = True

    _text = flow.Parent()

    PATTERN = re.compile('@([^:\s]+):([^:\s]+):(\S+)')

    def __init__(self, *args, **kwargs):
        super(GotoReferencesAction, self).__init__(*args, **kwargs)
        self._button_to_ref = {}

    def needs_dialog(self):
        return True

    def get_buttons(self):
        text = self._text.get()
        refs = self.PATTERN.findall(text)
        if not refs:
            return ['No Reference found, Sorry...']
        self._button_to_ref.clear()
        self._button_to_ref.update(
            [ ('%s:%s'%(t, n), (T,t,n)) for T, t, n in refs ]
        )
        return sorted(self._button_to_ref.keys())

    def run(self, button):
        if button.endswith('...'):
            return

        try:
            ref_type, ref_tag, ref_name = self._button_to_ref[button]
        except KeyError:
            self.message.set('<font color=blue>Ooops... :/ try again :/</font>')
            return self.get_result(refresh=True)

        if ref_type == 'Card':
            target = self._get_card(ref_name)

        elif ref_type == 'Sprint':
            target = self._get_sprint(ref_name)

        else:
            self.message.set('<font color=red>Unknown Type %r :/</font>'%(ref_type,))
            return self.get_result(close=False)

        if target is None:
            # something went wrong and should have updated self.message to explain what so:
            return self.get_result(close=False)

        return self.get_result(goto=target.oid())

    def _get_card(self, name):
        try:
            return self.root().project().all_cards.cards.get_mapped(name)
        except:
            self.message.set('<font color=red><pre>%s</pre></font>'%(traceback.format_exc()))


    def _get_sprint(self, name):
        try:
            return self.root().project().admin.sprints.sprints.get_mapped(name)
        except:
            self.message.set('<font color=red><pre>%s</pre></font>' % (traceback.format_exc()))


class CardCommentsValue(flow.values.Value):

    goto_references = flow.Child(GotoReferencesAction)

class VoteUpCardAction(flow.Action):

    _card = flow.Parent()

    def current_user_has_points(self):
        return self.root().project().admin.team.get_current_user_voting_points() > 0

    def needs_dialog(self):
        return not self.current_user_has_points()

    def get_buttons(self):
        self.message.set('It looks like you dont have voting points no more :/\nSorry...')
        return ['Ok', 'Show me !']

    def run(self, button):
        team = self.root().project().admin.team
        if button == 'Show me !':
            user = team.get_current_user()
            return self.get_result(goto=user.oid())
        elif button is not None:
            return

        try:
            can_vote = team.consume_current_user_voting_point()
        except:
            self.message.set('Error while voting:\n'+traceback.format_exc())
            return self.get_result(close=False)  # does not make any sens in a dialog-less action -____-"
            raise
        else:
            if can_vote:
                self._card.score.incr(1)

        # This was going somehow well for action inside context menu
        # but would not refresh in gui (parent detail page) until page reload :/
        # So let's just not...
        # nb_left = team.get_current_user_voting_points()
        # relation = self._card.__class__.vote_up
        # relation.ui(label='Vote up [%i Point(s) left]'%(nb_left,))

class FollowCardAction(flow.Action):

    _card = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._card.current_user_follow()


class UnfollowCardAction(flow.Action):

    _card = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._card.current_user_unfollow()

class TakeCardAction(flow.Action):

    _card = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._card.current_user_take_card()

class DeleteCardAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False
    _card = flow.Parent()

    confirm = flow.BoolParam().ui(true_text='I KNOW WHAT I\'M DOING !!!')

    def _get_all_cards(self):
        return self.root().project().all_cards.cards

    def _get_goto(self):
        return self.root().project().all_cards.oid()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.confirm.set(False)
        self.message.set('<h1><font color=red>!!! WARNING !!!</font></h1><br> NO UNDO !<br>Please confirm !')
        return ['Delete this Card for ever without Undo']

    def run(self, button):
        if not self.confirm.get():
            m = self.message.get()
            self.message.set(m+'<br>Please confirm !')
            return self.get_result(close=False)


        all_cards = self._get_all_cards()
        goto = self._get_goto()     # !!! get it before the card is removed from its map or its root() is itself !
        all_cards.remove(self._card.name())
        all_cards.touch()
        return self.get_result(goto=goto)


class SetDuplicateConnectAction(flow.ConnectAction):
    '''
    When user drops a card onto another one, it marks the dropped card as a duplicate of
    the other one.
    Only one card can be dropped at a time.
    '''

    _card = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            # Cards drop only
            return None

        try:
            objects[1]
        except IndexError:
            pass
        else:
            # single drop only !
            return None

        card = objects[0]
        if not isinstance(card, Card):
            # Card drops only !
            return None

        return 'Mark %r as duplicate of %r' % (card.title.get(), self._card.title.get())

    def run(self, objects, urls):
        # This is ensured by self.accept_label():
        card = objects[0]

        card.set_duplicate(of=self._card)

class SetNeededConnectAction(flow.ConnectAction):
    '''
    When user drops a card onto another one, it marks the dropped card as needed for
    the other one to be completed.
    Only one card can be dropped at a time.
    '''

    _card = flow.Parent()

    def accept_label(self, objects, urls):
        if urls:
            # Cards drop only
            return None

        try:
            objects[1]
        except IndexError:
            pass
        else:
            # single drop only !
            return None

        card = objects[0]
        if not isinstance(card, Card):
            # Card drops only !
            return None

        return 'Mark %r needed by %r' % (self._card.title.get(), card.title.get(),)

    def run(self, objects, urls):
        # This is ensured by self.accept_label():
        card = objects[0]

        self._card.set_needed_by(of=card)

class Card(flow.Object):

    _project = flow.Parent(3)

    title = flow.Param()
    description = flow.Param().ui(editor='textarea')

    _set_duplicate = flow.Child(SetDuplicateConnectAction)
    _set_needed = flow.Child(SetNeededConnectAction)

    with flow.group('Infos'):
        card_type = flow.Param(CardTypeValue.default(), CardTypeValue)
        score = flow.IntParam(0).ui(editable=False).watched()
        weight = flow.Param(CardWeightValue.default(), CardWeightValue).ui(editable=False).watched()
        epic = flow.Param(CardEpicValue.default(), CardEpicValue).ui(editable=False).watched()
        status = flow.Param(CardStatusValue.default(), CardStatusValue).ui(editable=False).watched()
        creator = flow.Param().ui(editable=False)
        client = flow.Param().watched()
        followers = flow.OrderedStringSetParam().ui(editable=False).watched()
        sprints_info = flow.Param().ui(hidden=True).watched()
        sprints = flow.Computed()

    with flow.group('Dates'):
        creation_date = flow.Param().ui(editor='datetime', editable=False)
        begun_date = flow.Param(None).ui(editor='datetime')
        finished_date = flow.Param(None).ui(editor='datetime')

    with flow.group('Actions'):
        vote_up = flow.Child(VoteUpCardAction)
        follow = flow.Child(FollowCardAction)
        unfollow = flow.Child(UnfollowCardAction)
        take_card = flow.Child(TakeCardAction)
        delete_card = flow.Child(DeleteCardAction)

    # with flow.group('Tasks'):
    #     add_task = flow.Child(CreateTaskAction)
    tasks = flow.Child(Tasks)

    comments = flow.Param('', CardCommentsValue).ui(editor='textarea')

    activity = flow.Child(activity.ActivityLog).ui(hidden=True)

    def to_dict(self):
        return dict(
            title=self.title.get(),
            description=self.description.get(),
            comments=self.comments.get(),
            # Infos
            card_type=self.card_type.get(),
            status=self.status.get(),
            creator=self.creator.get(),
            client=self.client.get(),
            score=self.score.get(),
            weight=self.weight.get(),
            epic=self.epic.get(),
            followers=self.followers.get(),
            sprints_infos=self.sprints_info.get(),
            # Dates
            creation_date=self.creation_date.get(),
            begun_date = self.begun_date.get(),
            finished_date = self.finished_date.get(),
            # Tasks
            tasks=self.tasks.to_list(),
            # Activity
            activity=self.activity.to_list(),
        )

    def as_text_ref(self, ref_tag):
        return '@Card:%s:%s'%(self.name(), ref_tag)

    def get_activity_followers(self):
        client = self.client.get()
        if not client:
            client = self.creator.get()
        logins = [client]
        logins.extend((self.followers.get() or []))

        return [ l for l in logins if l ]

    def log_activity(self, event_type, description):
        users_to_mail = self.get_activity_followers()
        self.activity.log_event(self, event_type, description, users_to_mail)

    def child_value_changed(self, child_value):
        # Auto Status To Weight <-> Planned
        if child_value is self.weight:
            if not self.get_effort():
                self.status.set('To Weight')
            elif self.epic.get():
                self.status.set('Planned')

        elif child_value is self.epic:
            if not self.epic.get():
                self.status.set('To Weight')
            elif self.get_effort():
                self.status.set('Planned')

        # Cool display for the sprint containing this Card:
        elif child_value is self.sprints_info:
            self.sprints.touch()

        # I Touch myself when param changeable by actions change
        # so that maps showing me will update my row:
        if child_value in (
            self.followers, self.score, self.status,
            self.weight, self.epic, self.client,
        ):
            # log activity
            event_type = 'Edit'
            current_login = self.root().project().admin.team.get_current_user_login()
            description = 'The %s of the Card %r was changed to %r by %s' % (
                child_value.name(),
                self.oid() + ' (%s)' % self.title.get(),
                child_value.get(),
                current_login,
            )
            self.log_activity(event_type, description)
            # touch myself for updates
            self.touch()

    def compute_child_value(self, child_value):
        if child_value is self.sprints:
            self.sprints.set(', '.join(self.get_sprint_names() or []))

    def current_user_follow(self):
        user = self.root().project().admin.team.get_current_user_login()
        self.followers.add(user, 0)

    def current_user_unfollow(self):
        user = self.root().project().admin.team.get_current_user_login()
        self.followers.remove(user)

    def current_user_take_card(self):
        user = self.root().project().admin.team.get_current_user_login()
        self.client.set(user)

    def get_follower_names(self):
        return self.followers.get()

    def get_effort(self):
        return self.weight.to_effort()

    def get_task_count(self):
        return len(self.tasks)

    def get_task_done(self):
        return self.tasks.get_done_count()

    def get_task_summary(self):
        count = self.get_task_count()
        if not count:
            return '-'
        return '%i/%i' % (self.get_task_done(), count)

    def needs_grooming(self):
        return self.status.get() in ('To Weight',)

    def is_ready(self):
        return self.status.get() in ('Planned',)

    def is_alive(self):
        return self.status.get() in ('In Progress', 'To Validate')

    def is_done(self):
        return self.status.get() in ('Done', 'Duplicate', 'Cancelled')

    def editing_done(self):
        '''
        Called right after a new card has been configured.
        (All cards visible with "Editing" status have failed configuring
        and should have a stach trace in their comments)
        '''
        self.status.set('To Weight')

    def add_to_sprint(self, sprint_name, timestamp):
        info = self.sprints_info.get() or {}
        if sprint_name in info:
            return
        info[sprint_name] = {'added':timestamp}
        self.sprints_info.set(info)
        self.touch() # update me in card views

    def remove_from_sprint(self, sprint_name):
        info = self.sprints_info.get() or {}
        if sprint_name not in info:
            return
        del info[sprint_name]
        self.sprints_info.set(info)
        self.touch() # update me in card views

    def has_sprint(self, sprint_name):
        return sprint_name in (self.sprints_info.get() or {})

    def get_sprint_names(self):
        info = self.sprints_info.get() or {}
        return sorted(info.keys())

    def task_started(self):
        if self.begun_date.get() is None:
            self.begun_date.set(time.time())

    def all_task_done(self):
        self.finished_date.set(time.time())

    def set_duplicate(self, other_card):
        '''
        Marks this Card as a duplicate of other_card
        '''
        self.status.set('Duplicate')

        comm_ref = '\nIs a duplicated of %s'%(other_card.as_text_ref('Dup'),)
        comm = self.comments.get()
        if comm_ref not in comm:
            comm += comm_ref
            self.comments.set(comm)

        comm_ref = '\nThe Card %s is a duplicate of this one.'%(self.as_text_ref('Dup'),)
        comm =  other_card.comments.get()
        if comm_ref not in comm:
            comm += comm_ref
            other_card.comments.set(comm)

    def set_needed_by(self, other_card):
        '''
        Marks this Card as needed by other_card (should be closed before)
        '''
        comm_ref = '\nIs needed by %s'%(other_card.as_text_ref('Need'),)
        comm = self.comments.get()
        if comm_ref not in comm:
            comm += comm_ref
            self.comments.set(comm)

        comm_ref = '\nThe Card %s is a needed to complete this one.'%(self.as_text_ref('Needed'),)
        comm =  other_card.comments.get()
        if comm_ref not in comm:
            comm += comm_ref
            other_card.comments.set(comm)

class ExportCardsAction(utils.ExportAction):

    def _get_export_type(self):
        return 'Cards'

    def _get_all_cards(self):
        return self.root().project().all_cards.cards

    def _get_data_to_save(self):
        all_cards = self._get_all_cards()
        card_dicts = []
        for card in all_cards.mapped_items():
            card_dicts.append(card.to_dict())

        return card_dicts

# class ExportCardsAction(flow.Action):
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
#     def _get_all_cards(self):
#         return self.root().project().all_cards.cards
#
#     def run(self, button):
#         all_cards = self._get_all_cards()
#         card_dicts = []
#         for card in all_cards.mapped_items():
#             card_dicts.append(card.to_dict())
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
#             json.dump(card_dicts, fh)
#
#         print "Cards Export Done: ", filename

class AllCards(flow.Map):

    _last_card_id = flow.IntParam()

    @classmethod
    def mapped_type(cls):
        return Card

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'Client', 'With', '#Tasks', 'Title', 'Sprints']

    def _item_cmp(self, name_a, name_b):
        return cmp(int(name_a[1:]), int(name_b[1:]))

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Score=item.score.get(),
            Weight='[%.1f] %s' % (item.get_effort(), item.weight.get()),
            Epic=item.epic.get() or '',
            Type=item.card_type.get(),
            Status=item.status.get(),
            Title=item.title.get() or '',
            Client=(item.client.get() or '').strip(),
            With=', '.join(item.get_follower_names()),
            Sprints=', '.join(item.get_sprint_names()),
        ))
        row['#Tasks'] = item.get_task_summary()

    def _fill_row_style(self, style, item, row):
        if item.is_done():
            style['icon'] = ('icons.status', 'DONE')
        elif item.is_alive():
            style['icon'] = ('icons.status', 'WIP')
        elif item.is_ready():
            style['icon'] = ('icons.status', 'INV')
        else:
            style['icon'] = ('icons.status', 'NYS')

    def make_unique_card_id(self):
        last_id = self._last_card_id.get()
        self._last_card_id.incr()
        next_id = self._last_card_id.get()
        if next_id-1 > last_id:
            return self.make_unique_card_id()
        return next_id

    def create_card(self, card_type):
        card_id = self.make_unique_card_id()
        card = self.add('C%i'%(card_id,))

        card.creation_date.set(time.time())
        card.card_type.set(card_type)

        creator = self.root().project().admin.team.get_current_user_login()
        card.creator.set(creator)

        return card

    def create_100_cards(self):
        for i in range(100):
            card = self.create_card(CardTypeValue.POLISH)
            card.title.set('Test Many Cards #%i'%(i,))

class AllCardsGroup(flow.Object):

    lb = flow.Label("<H2>This is the list of *All Cards Eva*<br>give it some time to load :p</H2>")
    cards = flow.Child(AllCards).ui(default_height=600, show_filter=True)

class MyCardsView(flow.DynamicMap):

    def mapped_names(self, page_num=0, page_size=None):
        return []

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'Client', 'With', '#Tasks', 'Title']


class CardsView(flow.DynamicMap):

    ICON = ('icons.gui', 'folder-white-shape')

    parent = flow.Parent()

    @classmethod
    def mapped_type(cls):
        return Card

    def filter_source(self):
        return self.parent

    def _all_cards(self):
        return self.root().project().all_cards.cards

    def mapped_names(self, page_num=0, page_size=None):
        all_cards = self._all_cards()
        filter = self.filter_source().get_filter()
        return [
            i.name()
            for i in all_cards.mapped_items(page_num, page_size)
            if filter(i)
        ]

    def get_mapped(self, name):
        return self._all_cards().get_mapped(name)

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'Client', 'With', '#Tasks', 'Title']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Score=item.score.get(),
            Weight=item.weight.get(),
            Epic=item.epic.get() or '',
            Type=item.card_type.get(),
            Status=item.status.get(),
            Title=item.title.get(),
            Client=(item.client.get() or '').strip(),
            With=', '.join(item.get_follower_names()),
        ))
        row['#Tasks'] = item.get_task_summary()

    def _fill_row_style(self, style, item, row):
        if item.is_done():
            style['icon'] = ('icons.status', 'DONE')
        elif item.is_alive():
            style['icon'] = ('icons.status', 'WIP')
        elif item.is_ready():
            style['icon'] = ('icons.status', 'INV')
        else:
            style['icon'] = ('icons.status', 'NYS')

class RefreshViewCardsAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False
    
    _view = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._view.cards.touch()

class CardsGroomingGroup(flow.Object):

    show_missing_epic = flow.BoolParam(False).watched()
    show_missing_weight = flow.BoolParam(False).watched()
    show_missing_client = flow.BoolParam(False).watched()

    refresh_list = flow.Child(RefreshViewCardsAction)

    cards = flow.Child(CardsView).ui(default_height=600, show_filter=True)

    def child_value_changed(self, child_value):
        self.cards.touch()

    def get_filter(self):
        lambdas = []

        if self.show_missing_epic.get():
            lambdas.append(lambda c: not c.epic.get())

        if self.show_missing_weight.get():
            lambdas.append(lambda c: c.weight.get() == 'Unknown')

        if self.show_missing_client.get():
            lambdas.append(lambda c: not (c.client.get() or '').strip())

        if not lambdas:
            return lambda c: False

        return lambda c, lambdas=lambdas: True in [ l(c) for l in lambdas ]


class _CreateTypedCardAction(flow.Action):

    # Those action a only used as a next_action of CreateCardAction
    SHOW_IN_PARENT_INLINE = False
    SHOW_IN_PARENT_DETAILS = False

    CARD_TYPE = None    # subclasses will specify this

    def get_cards_map(self):
        return self.root().project().all_cards.cards

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Create and Edit', 'Create this one and More...']

    def create_card(self):
        cards = self.get_cards_map()
        card = cards.create_card(card_type=self.CARD_TYPE)
        return card

    def configure_card(self, card):
        raise NotImplementedError()

    def clear_after_card_creation(self):
        return

    def run(self, button):
        new_card = self.create_card()
        try:
            self.configure_card(new_card)
        except Exception as err:
            stack = traceback.format_exc()
            new_card.comments.set('ERROR CONFIGURING CARD:\n'+stack)
            self.message.set(
                '<font color=red>Error Configuring Card :\'/</font><pre>\n%s\n</pre>'%(err,)
            )
            self.get_cards_map.touch()
            return self.get_result(close=False)

        else:
            new_card.editing_done()
            self.message.set('Card %r Created ! Congratulations \o/'%(new_card.name(),))
            self.get_cards_map().touch()
            if button.endswith('More...'):
                self.clear_after_card_creation()
                return self.get_result(close=False)
            else:
                return self.get_result(goto=new_card.oid())

class CreateFeatureRequestAction(_CreateTypedCardAction):

    CARD_TYPE = CardTypeValue.FEAT_REQ

    as_a = flow.Param()
    i_want_to = flow.Param()
    so_that_i_can = flow.Param()

    def configure_card(self, card):
        as_a = self.as_a.get().strip()
        if not as_a:
            raise ValueError('Missing "As A" field !')

        i_want_to = self.i_want_to.get().strip()
        if not i_want_to:
            raise ValueError('Missing "I Want To" field !')

        so_that_i_can = self.so_that_i_can.get().strip()
        if not so_that_i_can:
            raise ValueError('Missing "So That I Can" field !')

        title = so_that_i_can
        if len(title) > 80:
            title = title[:80]+'...'
        card.title.set(title)

        description = '\n'.join((
            'As a %s,'%(as_a,),
            'I want to %s,'%(i_want_to,),
            'So that I can %s.'%(so_that_i_can,),
        ))
        card.description.set(description)

    def clear_after_card_creation(self):
        self.so_that_i_can.set('')

class CreateBugReportAction(_CreateTypedCardAction):

    CARD_TYPE = CardTypeValue.BUG_REP

    as_a = flow.Param()
    when_i = flow.Param()
    it_should = flow.Param()
    but_it = flow.Param()

    def configure_card(self, card):
        as_a = self.as_a.get().strip()
        if not as_a:
            raise ValueError('Missing "As A" field !')

        when_i = self.when_i.get().strip()
        if not when_i:
            raise ValueError('Missing "When I" field !')

        it_should = self.it_should.get().strip()
        if not it_should:
            raise ValueError('Missing "I Should" field !')

        but_it = self.but_it.get().strip()
        if not but_it:
            raise ValueError('Missing "But It" field !')

        title = but_it
        if len(title) > 80:
            title = title[:80]+'...'
        card.title.set(title)

        description = '\n'.join((
            'As a %s,'%(as_a,),
            'When I %s,'%(when_i,),
            'It should %s,'%(it_should,),
            'But it %s.' % (but_it,),
        ))
        card.description.set(description)

    def clear_after_card_creation(self):
        self.but_it.set('')

class _CreateSimpleTypeCardTypeAction(_CreateTypedCardAction):

    title = flow.Param('')
    description = flow.Param('').ui(editor='textarea')

    def configure_card(self, card):
        card.title.set(self.title.get().strip())
        card.description.set(self.description.get().strip())

    def clear_after_card_creation(self):
        self.title.set('')
        self.description.set('')

class CreateResearchCardAction(_CreateSimpleTypeCardTypeAction):

    CARD_TYPE = CardTypeValue.RESEARCH


class CreatePolishCardAction(_CreateSimpleTypeCardTypeAction):
    CARD_TYPE = CardTypeValue.POLISH


class CreateOtherCardAction(_CreateSimpleTypeCardTypeAction):
    CARD_TYPE = CardTypeValue.OTHER


class CreateCardAction(flow.Action):

    ICON = ('icons.gui', 'plus-sign-in-a-black-circle')

    _create_feat_req = flow.Child(CreateFeatureRequestAction)
    _create_bug_rep = flow.Child(CreateBugReportAction)
    _create_research_card = flow.Child(CreateResearchCardAction)
    _create_polish_card = flow.Child(CreatePolishCardAction)
    _create_other_card = flow.Child(CreateOtherCardAction)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Select the type of Card you want to Create:')
        return CardTypeValue.CHOICES

    def run(self, button):
        next_actions = (
            self._create_feat_req,
            self._create_bug_rep,
            self._create_research_card,
            self._create_polish_card,
            self._create_other_card,
        )
        for action in next_actions:
            if action.CARD_TYPE == button:
                return self.get_result(next_action=action.oid())

        self.message.set('<font color=red>OOPS, No action found to create a %r Card'%(button,))
        return self.get_result(close=False)


