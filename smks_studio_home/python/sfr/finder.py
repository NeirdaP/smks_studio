"""
finder.py
===================================
Controller which process find and replace in a object providing text() function.
It use the regex module of python
.. codeauthor:: Steeve VINCENT (firegreen) <firegreen_dev@gmail.com>
"""

import collections, bisect
from threading import Thread
from time import sleep
import re


class ReplaceState(object):
    """
    Enum for the replacement state. Say if we had to replace or keep the current text
    """
    UNRESOLVED = 0
    REPLACE = 1
    KEEP_OLD = 2


class FindItem(object):
    """
    Structure describing the location of a text found by Finder
    """

    def __init__(self, position=-1, original_text=''):
        super(FindItem, self).__init__()
        self.position = position
        self.original_text = original_text
        self.length = len(original_text)

    def text(self):
        return self.original_text

    def contains(self, pos, length=1):
        return pos >= self.position and pos + length <= self.position + self.length


class ReplaceItem(FindItem):
    """
    Structure describing the location of a text found by Finder and which should be replaced by replacing_text
    An item have three possible state: UNRESOLVED, REPLACE, KEEP_OLD which tell whether the text have to be replaced or not
    or if no decision have been taken about this.
    """

    def __init__(self, position=-1, original_text='', replacing_text=''):
        super(ReplaceItem, self).__init__(position, original_text)
        self.state = ReplaceState.UNRESOLVED
        self.replacing_text = replacing_text


    def text(self):
        if self.state == ReplaceState.UNRESOLVED:
            return self.replacing_text
        elif self.state == ReplaceState.REPLACE:
            return self.replacing_text
        else:
            return self.original_text

    def preview_text(self):
        return '%s|%s' % (self.original_text, self.replacing_text)

    def keep_old(self):
        self.state = ReplaceState.KEEP_OLD

    def replace(self):
        self.state = ReplaceState.REPLACE


def _void_(progress):
    return False


class Finder(object):

    class _ItemsFoundSignal(object):
        """
        Signal which call callback when items are founded by Finder
        """

        def __init__(self):
            super(Finder._ItemsFoundSignal, self).__init__()
            self.connected_functions = set()
            self.block = False

        def connect(self, func):
            self.connected_functions.add(func)

        def __call__(self, new_items, all_items):
            if not self.block:
                for connected in self.connected_functions:
                    connected(new_items, all_items)

    def __init__(self, document, replacement):
        """
        :param document: object with text() function which return the content of the document
        :param replacement: tuple (str, str): wildcard -> replacing text
        """

        self._processed = False

        self.search_items = collections.OrderedDict()
        self.replace_items = collections.OrderedDict()

        self.stop_thread = False
        self.thread = None

        self.items_found = self._ItemsFoundSignal()
        self.notify_rate = 5  # number of items found before notifying handlers

        self.document = document
        self.replacement = [(re.compile(wildcard), replacing) for wildcard, replacing in replacement]

    def get_search_item(self, item_id):
        return list(self.search_items.values())[item_id]

    def get_next_search_item(self, text_position=-1, only_unresolved=False, set_progress=_void_):
        """
        Get the item found next to the text_position
        :param set_progress: function which notify the progress of this function (which may execute search process)
        """
        if not self.processed():
            self.search(set_progress)

        search_items = list(self.search_items.values())
        positions = list(self.search_items.keys())
        replace_items = list(self.replace_items.values())
        index = bisect.bisect_right(positions, text_position)
        try:
            if only_unresolved:
                while replace_items[index].state != ReplaceState.UNRESOLVED:
                    index = index + 1
            return search_items[index], replace_items[index]
        except IndexError:
            return None

    def preview(self):
        text = self.document.text()
        result = []
        i = 0
        replace_items = list(self.replace_items.values())
        for item_id, item in enumerate(self.search_items.values()):
            result.append(text[i:item.position])
            replacing = replace_items[item_id].preview_text()
            result.append(replacing)
            i = item.position+item.length
        result.append(text[i:])
        return ''.join(result)

    def result(self):
        text = self.document.text()
        result = []
        i = 0
        if not self.replace_items and not self.search_items:
            self.search()
        if len(self.replace_items) != len(self.search_items):
            replace_items = list(self.search_items.values())
        else:
            replace_items = list(self.replace_items.values())

        for item_id, item in enumerate(self.search_items.values()):
            result.append(text[i:item.position])
            replacing = replace_items[item_id].text()
            result.append(replacing)
            i = item.position+item.length
        result.append(text[i:])
        return ''.join(result)

    def item_at(self, pos, length=1):
        search_items = list(self.search_items.values())
        positions = list(self.search_items.keys())
        index = bisect.bisect_left(positions, pos) - 1
        end = bisect.bisect_right(positions, pos + length)
        while index < end:
            try:
                if search_items[index].contains(pos, length):
                    return search_items[index]
                index = index + 1
            except IndexError:
                break
        return

    def _add_search_item(self, match, replacing):
        if not self.item_at(match.start(), len(match.group(0))):
            search_item = FindItem(match.start(), match.group(0))
            self.search_items[match.start()] = search_item
            replace_item = ReplaceItem(match.start(), match.group(0), replacing)
            self.replace_items[match.start()] = replace_item
            return search_item
        return None

    def _search_process(self):
        text = self.document.text()
        self.search_items = dict()
        self.replace_items = dict()

        new_items = set()
        for wildcard, replacing in self.replacement:
            for match in wildcard.finditer(text):
                new_item = self._add_search_item(match, replacing)
                if new_item:
                    new_items.add(new_item)
                if len(new_items) >= self.notify_rate:
                    self.items_found(new_items, self.search_items)
                    new_items.clear()
                    sleep(0.01)
                if self.stop_thread:
                    return
            self.search_items = collections.OrderedDict(sorted(self.search_items.items(), key=lambda t: t[0]))
            self.replace_items = collections.OrderedDict(sorted(self.replace_items.items(), key=lambda t: t[0]))
        _replace_items = collections.OrderedDict()

        i = 0 # position in original text
        result = 0 # position in preview text

        for replace_item in self.replace_items.values():
            result = result + (replace_item.position - i)
            i = replace_item.position + replace_item.length
            replace_item.position = result
            _replace_items[result] = replace_item
            result = result + len(replace_item.preview_text())
            if self.stop_thread:
                return
            else:
                sleep(0.01)
        self.replace_items = _replace_items

        self.thread = None
        self._processed = True

    def search(self, set_progress=_void_):
        """
        Refresh the search and the replace items by finding in document all text corresponding to the wildcards
        :param set_progress: function which notify the progress (in float between 0 and 1) of the process
        """
        self.stop_search_process()
        text = self.document.text()
        cancel = False
        self.search_items = dict()
        self.replace_items = dict()

        for regex, replacing in self.replacement:
            if cancel:
                break
            for match in regex.finditer(text):
                self._add_search_item(match, replacing)
                cancel = set_progress(0.5 * match.start() / len(text))
            self.search_items = collections.OrderedDict(sorted(self.search_items.items(), key=lambda t: t[0]))
            self.replace_items = collections.OrderedDict(sorted(self.replace_items.items(), key=lambda t: t[0]))
        _replace_items = collections.OrderedDict()

        i, step, length = 0, 0, len(self.replace_items)
        result = 0
        for item in self.replace_items.values():
            if cancel:
                break
            result = result + (item.position - i)
            i = item.position + item.length
            item.position = result
            _replace_items[result] = item
            result = result + len(item.preview_text())
            step = step + 1
            set_progress(0.5 + 0.5 * step / length)
        self.replace_items = _replace_items

        self.items_found(self.search_items.values(), self.search_items)

        self._processed = True

    def processed(self):
        """
        :return: whether the search has been processed
        """
        return self._processed

    def start_search_process(self):
        "Run a search process into a new Thread"
        self.stop_search_process()
        self.thread = Thread(target=self._search_process)
        self.thread.start()

    def stop_search_process(self):
        "Stop the current Thread processing searching"
        if self.thread:
            self.stop_thread = True
            self.thread.join()
            self.stop_thread = False

    def unresolved_items(self):
        unresolved = []
        for i, replacement in enumerate(self.replace_items.values()):
            if replacement.state == ReplaceState.UNRESOLVED:
                unresolved.append(i)
        return unresolved
