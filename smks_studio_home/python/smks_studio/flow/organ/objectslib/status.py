'''

    organ.objects.status

    Defines some Objects handling statuses.

    Those are more example than generique objects.
    You may subclass them and override what's needed to handle your
    very own states.

'''

import kabaret.flow2 as flow


class Status(flow.values.ChoiceValue):
    CHOICES = {
        None: ('Okay', 'Not Okay'),
        'Okay': ('Not Okay',),
        'Not Okay': ('Okay',),
    }

    def choices(self):
        value = self.get()
        return self.__class__.CHOICES.get(value, [])

