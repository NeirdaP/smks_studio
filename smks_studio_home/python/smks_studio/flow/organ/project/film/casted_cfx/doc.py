# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject


def get_doc_string():
    return (
        '<hr><center><h1>CFX Doc</h1></center><hr>'
        'has yet to be written... :\'D<br>'
        'in the mean time: <a href="https://www.youtube.com/watch?v=wXQUhX89vtQ">Des Chats qui dansent!!!</a>'
    )

class CFXDoc(SmksObject):

    #ICON = 'bookmark_add'

    for_cfx_label = flow.Param(None).ui(label='').ui(editor='label',
        text=get_doc_string()
    )
