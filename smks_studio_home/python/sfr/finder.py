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

    def __init__(self, position=-1, original_text='', replacing_text=''):
        super(FindItem, self).__init__()
        self.position = position
        self.original_text = original_text
        self.length = len(original_text)
        self.replacing_text = replacing_text

    def text(self):
        return self.original_text


class ReplaceItem(FindItem):

    def __init__(self, position=-1, original_text='', replacing_text=''):
        super(ReplaceItem, self).__init__(position, original_text, replacing_text)
        self.state = ReplaceState.UNRESOLVED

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
        return self.search_items.values()[item_id]

    def get_next_search_item(self, text_position=-1, only_unresolved=False, set_progress=_void_):
        if not self.processed():
            import time
            start = time.time()
            self.search(set_progress)
            print "Total Find in %rs" % (time.time() - start)

        search_items = self.search_items.values()
        positions = self.search_items.keys()
        replace_items = self.replace_items.values()
        index = bisect.bisect_right(positions, text_position)
        try:
            if only_unresolved:
                while replace_items[index].state != ReplaceState.UNRESOLVED:
                    index = bisect.bisect_right(positions, search_items[index].position)
            return search_items[index], replace_items[index]
        except IndexError:
            return None

    def preview(self):
        text = self.document.text()
        result = []
        i = 0
        replace_items = self.replace_items.values()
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
        if len(self.replace_items) != len(self.search_items):
            replace_items = self.search_items.values()
        else:
            replace_items = self.replace_items.values()

        for item_id, item in enumerate(self.search_items.values()):
            result.append(text[i:item.position])
            replacing = replace_items[item_id].text()
            result.append(replacing)
            i = item.position+item.length
        result.append(text[i:])
        return ''.join(result)

    def _add_search_item(self, match, replacing):
        search_item = FindItem(match.start(), match.group(0), replacing)
        self.search_items[match.start()] = search_item
        return search_item

    def _search_process(self):
        text = self.document.text()
        self.search_items = dict()

        new_items = set()
        for wildcard, replacing in self.replacement:
            for match in wildcard.finditer(text):
                new_items.add(self._add_search_item(match, replacing))
                if len(new_items) >= self.notify_rate:
                    self.items_found(new_items, self.search_items)
                    new_items.clear()
                    sleep(0.01)
                if self.stop_thread:
                    return
        self.search_items = collections.OrderedDict(sorted(self.search_items.items(), key=lambda t: t[0]))

        self.replace_items = dict()
        i = 0
        result = ''
        for search_item in self.search_items.values():
            result = result + text[i:search_item.position]
            replace_item = ReplaceItem(len(result),
                                       text[search_item.position:search_item.position + search_item.length],
                                       search_item.replacing_text)
            self.replace_items[len(result)] = replace_item
            result = result + replace_item.preview_text()
            i = search_item.position + search_item.length
            if self.stop_thread:
                return
            else:
                sleep(0.01)
        self.replace_items = collections.OrderedDict(sorted(self.replace_items.items(), key=lambda t: t[0]))

        self.thread = None
        self._processed = True

    def search(self, set_progress=_void_):
        self.stop_search_process()
        text = self.document.text()
        cancel = False
        self.search_items = dict()

        for regex, replacing in self.replacement:
            if cancel:
                break
            for match in regex.finditer(text):
                self._add_search_item(match, replacing)
                cancel = set_progress(0.5 * match.start() / len(text))
        self.search_items = collections.OrderedDict(sorted(self.search_items.items(), key=lambda t: t[0]))

        self.replace_items = dict()
        values = self.search_items.values()
        i, step, length = 0, 0, len(values)
        result = 0
        for item in values:
            if cancel:
                break
            result = result + (item.position - i)
            replace_item = ReplaceItem(result, text[item.position:item.position + item.length], item.replacing_text)
            self.replace_items[result] = replace_item
            result = result + len(replace_item.preview_text())
            i = item.position + item.length
            step = step + 1
            set_progress(0.5 + 0.5 * step / length)
        self.replace_items = collections.OrderedDict(sorted(self.replace_items.items(), key=lambda t: t[0]))

        self.items_found(self.search_items.values(), self.search_items)

        self._processed = True

    def processed(self):
        """
        :return: whether the search has beed processed
        """
        return self._processed

    def start_search_process(self):
        self.stop_search_process()
        self.thread = Thread(target=self._search_process)
        self.thread.start()

    def stop_search_process(self):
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
