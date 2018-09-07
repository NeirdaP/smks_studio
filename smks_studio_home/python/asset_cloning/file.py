import json
import os
import logging


class SyncData:

    def __init__(self, filename=''):
        self.files = set()
        self.replacement = dict()
        if filename:
            if os.path.isfile(filename):
                self.load(filename)
            else:
                logging.warning("The file %r does not exist" % filename)

    def load(self, filename):
        with open(filename, 'r') as fd:
            content = fd.read()
        try:
            content = json.loads(content)
        except ValueError as e:
            logging.warning("The file %r is unreadable\n%r" % (filename, e))
            return
        for filename in content.get('files', []):
            self.files.add(filename)
        for wildcard in content.get('wildcard', []):
            self.replacement[wildcard['expression']] = wildcard['replace']

    def save(self, filename):
        content = dict()
        content['files'] = list(self.files)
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
