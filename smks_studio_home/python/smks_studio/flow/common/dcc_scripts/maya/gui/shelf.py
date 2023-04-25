import logging

try:
    import maya.cmds as cmds
except (ImportError, SyntaxError) as e:
    logging.getLogger("kabaret.smks_studio.maya").exception(
        "Cannot import cmds ! You should use this module in Maya"
    )
    cmds = None


def add_shelf_button(shelf_name, button_name, command):
    shelf = ''
    shelfs = cmds.lsUI(type='shelfLayout')
    if not shelfs:
        cmds.ToggleShelf()

    for shelf_layout in cmds.lsUI(type='shelfLayout'):
        if shelf_name.lower() in shelf_layout.lower():
            shelf = shelf_layout
            break

    if not shelf:
        for tab in cmds.lsUI(type='tabLayout'):
            if 'shelf' in tab.lower():
                shelf = cmds.shelfLayout(shelf_name, parent=tab)

    for button in (cmds.shelfLayout(shelf, q=True, childArray=True) or []):
        if button_name in cmds.shelfButton(button, q=True, label=True):
            cmds.deleteUI(button, control=True)

    cmds.shelfButton(
        label=button_name,
        annotation=button_name,
        image1='commandButton.png',
        command=(
            command
        ),
        sourceType="python",
        parent=shelf
    )

    if not shelfs:
        cmds.ToggleShelf()
