
import traceback
import re
import datetime, time

from kabaret import flow

from .task import Tasks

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

class CardStatusValue(flow.values.ChoiceValue):

    CHOICES = [
        'Editing', 'To Weight',
        'Planned', 'In Progress', 'To Validate', 'Done',
        'Cancelled'
    ]

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

class CardWeightValue(flow.values.ChoiceValue):

    CHOICES = ['Unknown', 'Light', 'Classic', 'Eavy', 'Whale']

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

class CardEpicValue(flow.values.ChoiceValue):

    _card = flow.Parent()

    @classmethod
    def default(cls):
        return None

    def choices(self):
        project = self.root().project()
        return project.admin.epics.get_epic_list()

class GotoReferencesAction(flow.Action):

    SHOW_IN_PARENT_INLINE = True


    _text = flow.Parent()

    PATTERN = re.compile('@(\S+)')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        text = self._text.get()
        refs = self.PATTERN.findall(text)
        if not refs:
            return ['No Reference found, Sorry...']
        return refs

    def run(self, button):
        if button.endswith('...'):
            return
        return self.get_result(goto=button)

class CardCommentsValue(flow.values.Value):

    goto_references = flow.Child(GotoReferencesAction)

class VoteUpCardAction(flow.Action):

    _card = flow.Parent()

    def current_user_has_points(self):
        return self.root().project().admin.get_current_user_voting_points() > 0

    def needs_dialog(self):
        return not self.current_user_has_points()

    def get_buttons(self):
        self.message.set('It looks like you dont have voting points no more :/\nSorry...')
        return ['Ok', 'Show me !']

    def run(self, button):
        admin = self.root().project().admin
        if button == 'Show me !':
            user = admin.get_current_user()
            return self.get_result(goto=user.oid())
        elif button is not None:
            return

        try:
            can_vote = admin.consume_current_user_voting_point()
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
        # nb_left = admin.get_current_user_voting_points()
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


class Card(flow.Object):

    _project = flow.Parent(3)

    title = flow.Param()
    description = flow.Param().ui(editor='textarea')
    comments = flow.Param('', CardCommentsValue).ui(editor='textarea')

    with flow.group('Infos'):
        card_type = flow.Param(CardTypeValue.default(), CardTypeValue)
        status = flow.Param(CardStatusValue.default(), CardStatusValue).ui(editable=False).watched(True)
        creator = flow.Param().ui(editable=False)
        score = flow.IntParam(0).ui(editable=False).watched(True)
        weight = flow.Param(CardWeightValue.default(), CardWeightValue).ui(editable=False)
        epic = flow.Param(CardEpicValue.default(), CardEpicValue).ui(editable=False).watched(True)
        followers = flow.OrderedStringSetParam().ui(editable=False).watched(True)

    with flow.group('Dates'):
        creation_date = flow.Param().ui(editor='datetime', editable=False)
        begun_date = flow.Param(None).ui(editor='datetime')
        finished_date = flow.Param(None).ui(editor='datetime')
        due_date = flow.Param().ui(editor='date').watched()
        time_to_due = flow.Computed()

    with flow.group('Actions'):
        vote_up = flow.Child(VoteUpCardAction)
        follow = flow.Child(FollowCardAction)
        unfollow = flow.Child(UnfollowCardAction)

    # with flow.group('Tasks'):
    #     add_task = flow.Child(CreateTaskAction)
    tasks = flow.Child(Tasks)

    def compute_child_value(self, child_value):
        if child_value is self.time_to_due:
            ddts = self.due_date.get()
            if ddts is None:
                self.time_to_due.set(None)
            else:
                dd = datetime.date.fromtimestamp(ddts)
                today = datetime.date.today()
                delta = dd-today
                self.time_to_due.set(delta.days)

    def child_value_changed(self, child_value):
        # time_to_due depends on due_date:
        if child_value == self.due_date:
            self.time_to_due.touch()

        # I Touch myself when param changeable by actions change
        # so that maps showing me will update my row:
        if child_value in (
            self.followers, self.score, self.status, self.time_to_due,
            self.epic,
            ):
            self.touch()

    def current_user_follow(self):
        user = self.root().project().admin.get_current_user_login()
        self.followers.add(user, 0)

    def current_user_unfollow(self):
        user = self.root().project().admin.get_current_user_login()
        self.followers.remove(user)

    def get_follower_names(self):
        return self.followers.get()

    def get_task_count(self):
        return len(self.tasks)

    def get_task_done(self):
        return self.tasks.get_done_count()

    def get_task_summary(self):
        count = self.get_task_count()
        if not count:
            return '-'
        return '%i/%i' % (self.get_task_done(), count)

    def is_ready(self):
        return self.status.get() in ('Planned',)

    def is_alive(self):
        return self.status.get() in ('In Progress', 'To Validate')

    def is_done(self):
        return self.status.get() in ('Done', 'Cancelled')

    def is_late(self):
        ttd = self.time_to_due.get()
        return ttd is not None and ttd < 0

    def get_due_summary(self):
        days = self.time_to_due.get()

        if days is None:
            return ''

        if self.is_done():
            return '\\o/'

        if days < 7:
            return '!! %i Day(s) !!' % (days,)
        if days < 0:
            return ':\'('
        return 'in %i Days' % (days,)

    def editing_done(self):
        '''
        Called right after a new card has been configured.
        (All cards visible with "Editing" status have failed configuring
        and should have a stach trace in their comments)
        '''
        self.status.set('To Weight')

    def task_started(self):
        if self.begun_date.get() is None:
            self.begun_date.set(time.time())

    def all_task_done(self):
        self.finished_date.set(time.time())

class AllCards(flow.Map):

    _last_card_id = flow.IntParam()

    @classmethod
    def mapped_type(cls):
        return Card

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'Due', 'By', 'With', '#Tasks', 'Title']

    def _item_cmp(self, name_a, name_b):
        return cmp(int(name_a[1:]), int(name_b[1:]))

    def _fill_row_cells(self, row, item):
        epic = item.epic.get()
        if epic is None:
            epic = '!!! ??? !!!'

        row.update(dict(
            Score=item.score.get(),
            Weight=item.weight.get(),
            Epic=epic,
            Type=item.card_type.get(),
            Status=item.status.get(),
            Title=item.title.get(),
            Due=item.get_due_summary(),
            By=item.creator.get(),
            With=', '.join(item.get_follower_names()),
        ))
        row['#Tasks'] = item.get_task_summary()

    def _fill_row_style(self, style, item, row):
        if item.is_done():
            style['icon'] = ('icons.status', 'DONE')
        elif item.is_late():
            style['icon'] = ('icons.status', 'WARN')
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

        creator = self.root().project().admin.get_current_user_login()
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
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'By', 'With', '#Tasks', 'Title']

class MyCardsGroup(flow.Object):

    cards = flow.Child(MyCardsView).ui(default_height=600)


class OpenCardsView(flow.DynamicMap):

    ICON = ('icons.gui', 'folder-white-shape')

    @classmethod
    def mapped_type(cls):
        return Card

    def _all_cards(self):
        return self.root().project().all_cards.cards

    def mapped_names(self, page_num=0, page_size=None):
        all_cards = self._all_cards()
        return [
            i.name()
            for i in all_cards.mapped_items(page_num, page_size)
            if i.is_alive()
        ]

    def get_mapped(self, name):
        return self._all_cards().get_mapped(name)

    def columns(self):
        return ['Score', 'Weight', 'Epic', 'Type', 'Status', 'By', 'With', '#Tasks', 'Title']

    def _fill_row_cells(self, row, item):
        epic = item.epic.get()
        if epic is None:
            epic = '!!! ??? !!!'

        row.update(dict(
            Score=item.score.get(),
            Weight=item.weight.get(),
            Epic=epic,
            Type=item.card_type.get(),
            Status=item.status.get(),
            Title=item.title.get(),
            Due=item.get_due_summary(),
            By=item.creator.get(),
            With=', '.join(item.get_follower_names()),
        ))
        row['#Tasks'] = item.get_task_summary()

    def _fill_row_style(self, style, item, row):
        if item.is_done():
            style['icon'] = ('icons.status', 'DONE')
        elif item.is_late():
            style['icon'] = ('icons.status', 'WARN')
        elif item.is_alive():
            style['icon'] = ('icons.status', 'WIP')
        elif item.is_ready():
            style['icon'] = ('icons.status', 'INV')
        else:
            style['icon'] = ('icons.status', 'NYS')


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

        except Exception, err:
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


