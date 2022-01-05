# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import re

WORD_MATCHER = re.compile(r'[a-z]+[A-Z]|[a-z0-9]*[0-9]|[A-Z]+|[a-z]+')


def titlelized(sentence):
    """
    :type sentence: str
    :return: titled string with space between each caps
    """
    title = sentence.replace('.', ' ').replace('_', ' ')
    # reverse string to handle continuous upper case, e.g. BBKing give BBK ing without reversing
    reversed_title = title[::-1]
    titles = WORD_MATCHER.findall(reversed_title)
    if titles:
        titles.reverse()
        title = ' '.join((t[::-1] for t in titles))
    return title.title()
