# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import re

CAP_MATCHER = re.compile(r'[A-Z][a-z]*|[0-9][a-z0-9]*')


def titlelized(sentence):
    """
    :type sentence: str
    :return: titled string with space between each caps
    """
    title = sentence.replace('.', ' ').replace('_', ' ')
    titles = CAP_MATCHER.findall(title)
    if titles:
        title = ' '.join(titles)
    return title.title()
