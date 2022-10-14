import functools
import os
from pprint import pprint

import six
from kabaret.app import resources
from kabaret.app.ui.view import ViewMixin
from .utils import make_vertical_layout, make_horizontal_layout


class ResolveFlowView(ViewMixin):

    WIN_ID = "Kabaret Context"  # should be unique for single instancing

    @classmethod
    def view_type_name(cls):
        return "FlowView"

    @classmethod
    def get_context_oid(cls):
        return os.environ.get('KABARET_CONTEXT_OID')

    def __init__(self, session, view_id, *args, **kwargs):
        super(ResolveFlowView, self).__init__(session, view_id)
        self._dialogs = dict()
        self._main_window_manager = session.main_window_manager

        self._loop_running = False
        self.ui_dispatcher = None
        self.window = None
        self._context_oid = self.get_context_oid()
        self._current_oid = self._context_oid
        self._config = {
            "show_hidden_relations": False,
            "show_protected_relations": False,
        }

    def current_oid(self):
        return self._current_oid

    def _get_icon(self, icon_name, resource_folder='icons.flow'):
        if isinstance(icon_name, six.string_types):
            icon_ref = (resource_folder, icon_name)
        else:
            icon_ref = icon_name
        try:
            icon = resources.get(*icon_ref)
        except resources.NotFoundError as err:
            self.session.log_debug("WARNING: RESOURCE NOT FOUND: %r" % (err,))
            return None
        return icon

    def _get_config_icon(self, ui_config):
        icon_name = ui_config.get('icon', 'object')
        if not icon_name:
            return None
        return self._get_icon(icon_name)

    def _run_action(self, action_oid, button, *args):
        from .. import utils

        fusion = utils.get_fusion_object()
        ui = fusion.UIManager

        try:
            self._dialogs[action_oid]
        except KeyError:
            pass
        else:
            self._dialogs[action_oid].Close()
            del self._dialogs[action_oid]

        dialog = self.ui_dispatcher.AddDialog(
            {
                'ID': "MessageInfo",
                'WindowTitle': "MessageInfo",
            },
            ui.VGroup([
                ui.Label({'ID': 'label_1', 'Text': 'My text'})
            ])
        )
        dialog.Exec()

        try:
            result = self.session.cmds.Flow.run_action(action_oid, button)
        except Exception:
            import traceback
            traceback.print_exc()
            raise RuntimeError("Cannot Run action {}".format(action_oid))
        result = result or {}

        if result.get('refresh', False):
            pass

        goto_oid = result.get('goto')
        if goto_oid is not None:
            view_type_name = result.get('goto_target_type', 'FlowView')
            view = self.session.find_view(
                view_type_name=view_type_name,
            )
            if view is None:
                view = self.session.add_view(
                    view_type_name=view_type_name
                )
            view.goto_request(goto_oid)

        next_oid = result.get('next_action')
        if next_oid is not None:
            self.goto(next_oid)
            return

        if action_oid == self.current_oid() and result.get('close', True):
            self.on_action_result_close()

    def trigger_action(self, action_oid, *args):
        import DaVinciResolveScript as bmd

        from .. import utils

        if not self.session.cmds.Flow.action_needs_dialog(action_oid):
            self._run_action(action_oid, None)
            return
        try:
            self.make_dialog(action_oid)
        except Exception:
            import traceback
            traceback.print_exc()
            raise

    def _create_window(self):
        from .. import utils
        import DaVinciResolveScript as bmd

        fusion = utils.get_fusion_object()
        resolve = utils.get_resolve_object()
        ui = fusion.UIManager

        self._loop_running = False
        self.ui_dispatcher = bmd.UIDispatcher(ui)

        self.window = {
            'ID': self.WIN_ID,
            'WindowTitle': self.WIN_ID,
            'Geometry': {1: 100, 2: 100, 3: 500, 4: 300},
        }

        oid = self._context_oid

        relations, mapped_names = self.session.cmds.Flow.ls(
            oid,
            show_hidden=self._config['show_hidden_relations'],
            show_protected=self._config['show_protected_relations'],
            context='Flow.details'
        )

        last_group = None
        # group_items = {None: parent_item}
        create_groups = self._config.get('group_relations', False)
        maps = []

        widgets = []
        actions = dict()

        for (
                related_oid, relation_name, relation_type,
                is_action, is_map, ui_config,
        ) in relations:
            if create_groups:
                group = ui_config.get('group')
                if group != last_group:
                    last_group = group

            label = ui_config.get('label')
            if label is None:
                label = relation_name.replace('_', ' ').title()

            icon = self._get_config_icon(ui_config)

            if is_action:
                print(relation_name)
                widgets.append(ui.Button({'ID': relation_name, 'Text': label, "Icon": icon}))
                actions[relation_name] = related_oid

            elif is_map:
                pass  # NotImplemented

            elif relation_type in ('Param', 'Computed'):
                pass  # NotImplemented

            elif relation_type == 'Child':
                pass  # NotImplemented

            elif relation_type == 'Parent':
                pass  # NotImplemented

            elif relation_type == 'Connection':
                pass  # NotImplemented
            else:
                raise ValueError(
                    'Unsupported relation %r under %r' % (relation_type, oid)
                )

        def on_close(*args):
            self.ui_dispatcher.ExitLoop()

        self.window[1] = make_vertical_layout(ui, "KabaretMainLayout", widgets)
        print(self.window)
        pprint(self.window)
        self.window = self.ui_dispatcher.AddWindow(self.window)

        for action_id, oid in actions.items():
            self.window.On[action_id].Clicked = functools.partial(self.trigger_action, oid)
        self.window.On[self.window.ID].Close = on_close

    def show(self):
        if not self.window:
            self._create_window()
        self.window.Show()
        if not self._loop_running:
            self.ui_dispatcher.RunLoop()
            self._loop_running = True

    def ensure_visible(self):
        self.show()

    def on_hide(self):
        '''
        Called when the view's dock is hidden.
        Beware that consecutive hide/show happens when floating a view...
        '''
        pass

    def on_show(self):
        '''
        Called when the view's dock is shown.
        Beware that consecutive hide/show happens when floating a view...
        '''
        pass

    def delete_view(self):
        pass

    def _apply_choice_value(self, widget, related_oid, *args):
        from smks_studio.flow.common.dcc_scripts.resolve import utils
        fusion = utils.get_fusion_object()
        ui = fusion.UIManager

        # resolve widget are not instanced locally, so we manage this with names
        if widget.ClassName == "UIComboBox":
            self.session.cmds.Flow.set_value(related_oid, widget.CurrentText)
        else:
            self.session.cmds.Flow.set_value(related_oid, widget.Text)

    def make_dialog(self, action_oid):
        from smks_studio.flow.common.dcc_scripts.resolve import utils

        fusion = utils.get_fusion_object()
        ui = fusion.UIManager
        oid = action_oid

        dialog = {
            'ID': oid,
            'WindowTitle': oid,
            'Geometry': {1: 150, 2: 150, 3: 400, 4: 200},
        }

        buttons = self.session.cmds.Flow.get_action_buttons(oid)

        relations, mapped_names = self.session.cmds.Flow.ls(
            oid,
            show_hidden=self._config['show_hidden_relations'],
            show_protected=self._config['show_protected_relations'],
            context='Flow.details'
        )

        last_group = None
        # group_items = {None: parent_item}
        create_groups = self._config.get('group_relations', False)
        maps = []

        widgets = []
        actions = dict()

        for (
                related_oid, relation_name, relation_type,
                is_action, is_map, ui_config,
        ) in relations:
            if create_groups:
                group = ui_config.get('group')
                if group != last_group:
                    last_group = group

            label = ui_config.get('label')
            if label is None:
                label = relation_name.replace('_', ' ').title()

            icon = self._get_config_icon(ui_config)

            if relation_type in ('Param', 'Computed'):
                value = self.session.cmds.Flow.get_value(related_oid)

                if ui_config.get("editor_type") in ("choice", "choices"):
                    combo_box = ui.ComboBox({'ID': relation_name, 'Text': label,
                                 'Events': {'CurrentIndexChanged': True}})
                    choices = self.session.cmds.Flow.get_value_choices(related_oid)
                    combo_box.AddItems([""] + list(choices))
                    combo_box.CurrentText = value
                    widgets.append(make_horizontal_layout(
                        ui, relation_name + "Layout", [ui.Label({"Text": label}), combo_box]
                    ))
                elif ui_config.get("editor_type") in ("label",):
                    label = ui.Label({'ID': relation_name, 'Text': ui_config.get("label") or value,
                                 'Events': {'EditingFinished': True}})
                    widgets.append(label)
                else:
                    line_edit = ui.LineEdit({'ID': relation_name, 'Text': value,
                                 'Events': {'EditingFinished': True}})
                    widgets.append(line_edit)
            else:
                raise ValueError(
                    'Unsupported relation %r under %r' % (relation_type, oid)
                )

        ui_buttons = []

        for button in self.session.cmds.Flow.get_action_buttons(oid):
            ui_buttons.append(ui.Button({'ID': button, 'Text': button}))

        ui_buttons = make_horizontal_layout(ui, "DialogButtons", ui_buttons)
        ui_buttons["Weight"] = 1
        widgets.append(ui_buttons)

        dialog[1] = make_vertical_layout(ui, "KabaretDialog", widgets)
        print(dialog)
        # ui_dispatcher = bmd.UIDispatcher(ui)
        dialog = self.ui_dispatcher.AddWindow(dialog)

        def on_close(*args):
            dialog.Hide()
            dialog.DeleteLater()

        # for action_id, oid in actions.items():
        #     self.window.On[action_id].Clicked = functools.partial(self.trigger_action, oid)

        for button in self.session.cmds.Flow.get_action_buttons(oid):
            dialog.On[button].Clicked = functools.partial(self._run_action, action_oid, button)

        for (related_oid, relation_name, relation_type, _, _, ui_config) in relations:
            if relation_type in ('Param', 'Computed'):
                if ui_config.get("editor_type") in ("choice", "choices"):
                    dialog.On[relation_name].CurrentIndexChanged = functools.partial(
                        self._apply_choice_value, dialog.Find(relation_name), related_oid
                    )
                elif ui_config.get("editor_type") in ("label",):
                    pass
                else:
                    dialog.On[relation_name].EditingFinished = functools.partial(
                        self._apply_choice_value, dialog.Find(relation_name), related_oid
                    )

        dialog.On[dialog.ID].Close = on_close

        self._dialogs[action_oid] = dialog
        dialog.Show()
