# lib imports

import kabaret.flow2 as flow

 
def get_doc_string():
    return (
        '<hr><center><h1>CFX Doc</h1></center><hr>'
        'has yet to be written... :\'D<br>'
        'in the mean time: <a href="https://www.youtube.com/watch?v=wXQUhX89vtQ">Des Chats qui dansent!!!</a>'
    )

class CFXDoc(flow.Object):

    ICON = 'bookmark_add'

    for_cfx_label = flow.Param(None).ui(label='').ui(editor='label',
        label=get_doc_string()
    )
