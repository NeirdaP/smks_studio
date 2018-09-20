import json
import os
import logging


class Descriptor:

    def __init__(self, filename=''):
        self.files = set()
        self.replacement = set()
        if filename:
            if os.path.isfile(filename):
                self.load(filename)
            else:
                logging.warning("The file %r does not exist" % filename)

    def add_entry(self, source_file, destination_file):
        self.files.add((source_file, destination_file))

    def add_entries(self, entries):
        """
        :param entries: list of tuple(str, str) -> source, destination
        """
        for entry in entries:
            self.files.add(entry)

    def add_replacement(self, expression, replacing_text):
        self.replacement.add((expression, replacing_text))

    def get_destination_for_source(self, asked_source):
        asked_source = asked_source.replace('/', '\\')
        for source, destination in self.files:
            if source == asked_source:
                return destination
        return None

    def get_source_for_destination(self, asked_destination):
        asked_destination = asked_destination.replace('/', '\\')
        for source, destination in self.files:
            if destination == asked_destination:
                return source
        return None

    def load(self, filename):
        with open(filename, 'r') as fd:
            content = fd.read()
        try:
            content = json.loads(content)
        except ValueError as e:
            logging.warning("The file %r is unreadable\n%r" % (filename, e))
            return
        for src_dst in content.get('files', []):
            self.files.add((src_dst['source'], src_dst['destination']))
        for wildcard in content.get('wildcard', []):
            self.replacement.add((wildcard['expression'], wildcard['replace']))

    def save(self, filename):
        content = dict()
        content['files'] = list()
        for source, destination in self.files:
            content['files'].append(
                dict(
                    source=source,
                    destination=destination
                )
            )
        content['wildcard'] = list()
        for expression, replace in self.replacement:
            content['wildcard'].append(
                dict(
                    expression=expression,
                    replace=replace
                )
            )
        with open(filename, 'w') as fd:
            json.dump(content, fd)
