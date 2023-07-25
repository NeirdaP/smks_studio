# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

try:
    from html import escape as html_escape
except ImportError:
    from cgi import escape as html_escape

from .color import ERROR_COLOR, WARNING_COLOR, SUCCESS_COLOR


def error_message(message):
    return "<font color=%r>%s</font>" % (ERROR_COLOR, message)


def warning_message(message):
    return "<font color=%r>%s</font>" % (WARNING_COLOR, message)


def success_message(message):
    return "<font color=%r>%s</font>" % (SUCCESS_COLOR, message)


def basic_markdown_to_html(text):
    from smks_studio.utils.file import replace_path, find_path
    new_content = []
    in_list = False
    for line in text.split('\n'):
        path = find_path(line)
        if path:
            link = path.replace('\\', '/')
            if os.path.isfile(link):
                link = os.path.dirname(link)
            line = line.replace(path, '<a href="{}" style="color:#05A5B5">{}</a>'.format(
                link, path
            ))
            print(path, line)
        if in_list:
            if line.startswith(" * "):
                new_content.append("<li>{}</li>".format(line[3:]))
            else:
                new_content.append(line)
                new_content.append("</ul>")
                in_list = False
        else:
            if line.startswith(" * "):
                new_content.append("<ul>")
                new_content.append("<li>{}</li>".format(line[3:]))
                in_list = True
            else:
                new_content.append(line)
                new_content.append("<br/>")
    return ''.join(new_content)


class HtmlInfoLine(object):

    class Col(object):

        def __init__(self, text):
            super(HtmlInfoLine.Col, self).__init__()
            self._text = text
            self._raw = False # True wen self._text is already html
            self._color = None
            self._bold = False
            self._italic = False
            self._underlined = False

        def color(self, color):
            self._color = color
            return self

        def red(self, b=True):
            return self.color(b and '#500000' or None)
        
        def orange(self, b=True):
            return self.color(b and '#CC6600' or None)
        
        def green(self, b=True):
            return self.color(b and 'green' or None)

        def blue(self, b=True):
            return self.color(b and '#4488FF' or None)

        def B(self):
            return self.bold(True)

        def bold(self, b=True):
            self._bold = b
            return self

        def I(self):
            return self.italic(True)

        def italic(self, b=True):
            self._italic = b
            return self

        def U(self):
            return self.underlined(True)

        def underlined(self, b=True):
            self._underlined = b
            return self

        def set(self, bold=None, italic=None, underlined=None):
            if bold is not None:
                self.bold(bold)
            if italic is not None:
                self.italic(italic)
            if underlined is not None:
                self.underlined(underlined)
            return self

        def to_td(self):
            if self._raw:
                return self._text

            b = '<td>'
            e = '</td>'
            if self._color is not None:
                b += '<font color='+str(self._color)+'>'
                e += '</font>'
            if self._bold:
                b += '<b>'
                e += '</b>'
            if self._italic:
                b += '<i>'
                e += '</i>'
            if self._underlined:
                b += '<u>'
                e += '</u>'
            return b+html_escape(self._text)+e

    def __init__(self):
        super(HtmlInfoLine, self).__init__()
        self._cols = []

    def prepend(self, text):
        col = self.Col(text)
        self._cols.insert(0, col)
        return col
    
    def prepend_raw(self, data):
        col = self.prepend(data)
        col._raw = True
        return col

    def add(self, text):
        col = self.Col(text)
        self._cols.append(col)
        return col

    def add_raw(self, data):
        col = self.add(data)
        col._raw = True
        return col
        
    def merge_html_table(self, html):
        html = html[html.find('>')+1:] # drop first balise (<table>)
        html = html[html.find('>')+1:] # drop second balise (<tr>)
        html = html[html.find('>')+1:] # drop third balise (<td> of <td>|</td>)
        html = html[html.find('>')+1:] # drop fourth balise (</td> of <td>|</td>)
        html = html[:html.rfind('<')]  # drop last balise (</tr>)
        html = html[:html.rfind('<')]  # drop last balise again (</table>)
        html = html[:html.rfind('<')]  # drop last balise again (</td> of <td>|</td>)
        html = html[:html.rfind('<')]  # drop last balise again (<td> or <td>|</td>)
        col = self.add(html)
        col._raw = True

    def to_html(self, spacing=5):
        if not self._cols:
            return ''
        ret = ['<table cellspacing=%s border=10"><tr>' % (spacing,)]
        for col in self._cols:
            if col._text:
                ret += [col.to_td()]
        ret += ['</tr></table>']
        return '\n'.join(ret)
    
    def to_string(self):
        if not self._cols:
            return '' 
        ret = ' '.join([col._text for col in self._cols if col._text])
        return ret


def html_table(dict_or_items, titled_keys=True):
    if titled_keys:
        title_key = lambda x: str(x).replace('_', ' ').strip().title()
    else:
        title_key = lambda x: x

    try:
        items = dict_or_items.items()
    except AttributeError:
        items = dict_or_items
    ret = ['<table>']
    for k, v in items:
        k = title_key(k)
        ret += [
            '<tr>',
                '<td>', str(k), '</td>',
                '<td>', str(v), '</td>',
            '</tr>',
        ]
    ret += ['</table>'] 
    return '\n'.join(ret)
