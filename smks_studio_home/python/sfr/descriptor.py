"""
descriptor.py
===================================
Use Descriptor to have an interface between another script and SFR. It makes a file which can be used as input by this
application
.. author:: Steeve VINCENT (firegreen) <firegreen_dev@gmail.com>
"""

import json
import os
import logging
from collections import OrderedDict


class Descriptor:
    """
    Data structure which define files to change and replacement to do
    """

    def __init__(self, filename=''):
        self.files = OrderedDict() # set of tuple(str, str) -> source_file, destination_file
        self.replacement = OrderedDict() # set of tuple(str, str) -> wildcard, replacing_text
        if filename:
            if os.path.isfile(filename):
                self.load(filename)
            else:
                logging.warning("The file %r does not exist" % filename)

    def add_entry(self, source_file, destination_file):
        """
        :param source_file: file to process
        :param destination_file: file which will contain the result of find'n'replace
        """
        self.files[source_file.replace('\\', '/')] = destination_file.replace('\\', '/')

    def add_entries(self, entries):
        """
        :param entries: list of tuple(str, str) -> source, destination
        """
        for entry in entries:
            self.files[entry[0].replace('\\', '/')] = entry[1].replace('\\', '/')

    def add_replacement(self, expression, replacing_text):
        """
        :param expression: regex expression
        :param replacing_text: replacing text
        """
        self.replacement[expression] = replacing_text

    def get_destination_for_source(self, asked_source):
        return self.files.get(asked_source)

    def get_source_for_destination(self, asked_destination):
        for source, destination in self.files.iteritems():
            if destination == asked_destination:
                return source
        return None

    def load(self, filename):
        """
        Load a JSON file created by a Descriptor object
        """
        with open(filename, 'r') as fd:
            content = fd.read()
        try:
            content = json.loads(content)
        except ValueError as e:
            logging.warning("The file %r is unreadable\n%r" % (filename, e))
            return
        for src_dst in content.get('files', []):
            self.files[src_dst['source']] = src_dst['destination']
        for wildcard in content.get('wildcard', []):
            self.replacement[wildcard['expression']] = wildcard['replace']

    def save(self, filename):
        """
        Save the data into a JSON file
        """
        content = dict()
        content['files'] = list()
        for source, destination in self.files.iteritems():
            content['files'].append(
                dict(
                    source=source,
                    destination=destination
                )
            )
        content['wildcard'] = list()
        for expression, replace in self.replacement.iteritems():
            content['wildcard'].append(
                dict(
                    expression=expression,
                    replace=replace
                )
            )
        with open(filename, 'w') as fd:
            json.dump(content, fd)
