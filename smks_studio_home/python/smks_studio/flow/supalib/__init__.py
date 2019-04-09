# lib imports
import os

import kabaret.flow as flow

# icons
from smks_studio.resources import status as _, flow as __, gui as ___
from browser import Browser


class SupalibProject(flow.Object):

    browser = flow.Child(Browser)

    def __init__(self, *args, **kwargs):
        super(SupalibProject, self).__init__(*args, **kwargs)
