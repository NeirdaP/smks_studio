import os
from collections import OrderedDict

from qtpy import QtWidgets, QtCore, QtGui


def create_separator(shape=QtWidgets.QFrame.HLine, shadow=QtWidgets.QFrame.Sunken):
    sep = QtWidgets.QFrame()
    sep.setFrameShape(shape)
    sep.setFrameShadow(shadow)
    return sep


class ComboBoxStyleDelegate(QtWidgets.QItemDelegate):

    def __init__(self, combo_box, *args, **kwargs):
        super(ComboBoxStyleDelegate, self).__init__(*args, **kwargs)
        self.combo_box = combo_box

    def paint(self, painter, option, index):
         myOption = option
         myOption.state &= ~QtWidgets.QStyle.State_Selected
         super(ComboBoxStyleDelegate, self).paint(painter, myOption, index)

    def update_color(self):
        bg_color = self.combo_box.itemData(self.combo_box.currentIndex(), QtCore.Qt.BackgroundColorRole)
        if not bg_color or not bg_color.isValid():
            self.combo_box.setStyleSheet("")
            return
        fg_color = self.combo_box.itemData(self.combo_box.currentIndex(), QtCore.Qt.ForegroundRole)
        self.combo_box.setStyleSheet("QComboBox {background-color: %s; color: %s;}" % (bg_color.name(), fg_color.name()))
        self.combo_box.update()


class OCIOConvertUi(QtWidgets.QDialog):
    input_spaces = OrderedDict([
        ("sRGB Gamma2.2", "Utility - sRGB - Texture"),
        ("Raw", "Utility - Raw"),
        ("sRGB Linear", "Utility - Linear - sRGB"),
        ("Substance", "Utility - sRGB - Texture"),
        ("ACEScg", "ACES - ACEScg"),
        ("ACES 2", "ACES - ACES2065-1"),
        ("Rec.709", "Utility - Linear - Rec.709"),
        ("No Color Conversion", ''),
        ("SKIP", None)
    ])

    output_spaces = OrderedDict([
        ("ACEScg", "ACES - ACEScg"),
        ("ACES 2", "ACES - ACES2065-1"),
        ("sRGB Gamma2.2", "Utility - sRGB - Texture"),
        ("sRGB Linear", "Utility - Linear - sRGB"),
        ("Raw", "Utility - Raw"),
        ("Rec.709", "Output - Rec.709")
    ])

    COLORS = dict({
        'ACEScg': (QtGui.QColor('#051842'), QtGui.QColor('#D0D0EE')),
        'ACES 2': (QtGui.QColor('#051858'), QtGui.QColor('#D0D0EE')),
        'sRGB Gamma2.2': (QtGui.QColor('#340002'), QtGui.QColor('#EED0D0')),
        'Substance': (QtGui.QColor('#340002'), QtGui.QColor('#EED0D0')),
        'sRGB Linear': (QtGui.QColor('#220005'), QtGui.QColor('#EED0D0')),
        'Raw': (QtGui.QColor('#000000'), QtGui.QColor('#DDDDDD')),
        'SKIP': (QtGui.QColor('#444444'), QtGui.QColor('#999999'))
    })

    def __init__(self, textures_to_convert, parent=None):
        super(OCIOConvertUi, self).__init__(parent=parent)

        self.scroll_area = QtWidgets.QScrollArea()
        main_layout = QtWidgets.QVBoxLayout()
        main_layout.addWidget(self.scroll_area)
        self.setLayout(main_layout)

        self.main_widget = QtWidgets.QWidget()
        self.scroll_area.setWidget(self.main_widget)
        self.scroll_area.setStyleSheet("QScrollArea {background: palette(window);}")
        form_layout = QtWidgets.QFormLayout()
        form_layout.setRowWrapPolicy(QtWidgets.QFormLayout.DontWrapRows)
        form_layout.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldsStayAtSizeHint)
        form_layout.setFormAlignment(QtCore.Qt.AlignRight)
        form_layout.setLabelAlignment(QtCore.Qt.AlignLeft)
        self.main_widget.setLayout(form_layout)

        self.input_fields = dict()
        fields = []

        for texture_path in textures_to_convert:
            combo_box = QtWidgets.QComboBox()
            combo_box.setItemDelegate(ComboBoxStyleDelegate(combo_box))
            for i, input in enumerate(self.input_spaces.keys()):
                combo_box.addItem(input)
                idx = combo_box.model().index(i, 0)
                if input in self.COLORS:
                    combo_box.model().setData(idx, self.COLORS[input][0], QtCore.Qt.BackgroundColorRole)
                    combo_box.model().setData(idx, self.COLORS[input][1], QtCore.Qt.ForegroundRole)
                combo_box.currentIndexChanged.connect(combo_box.itemDelegate().update_color)
                combo_box.itemDelegate().update_color()

            combo_box.setCurrentIndex(combo_box.count()-2)
            upper_path = os.path.basename(texture_path).rsplit('.', 1)[0].upper()
            if any((texture_type in upper_path for texture_type in ["_RGB", "_DIFF", "_SPEC", "_BASECOLOR"])):
                combo_box.setCurrentIndex(0)

            label = "<b>%s</b> (%s)" % (os.path.basename(texture_path), texture_path)
            self.input_fields[texture_path] = combo_box
            fields.append((label, combo_box))

        for label, combo_box in reversed(sorted(fields, key=lambda x: x[0])):
            form_layout.addRow(label, combo_box)

        self.output_field = QtWidgets.QComboBox()
        for i, output in enumerate(self.output_spaces.keys()):
            self.output_field.addItem(output)
            idx = self.output_field.model().index(i, 0)
            self.output_field.setItemDelegate(ComboBoxStyleDelegate(self.output_field))

            if output in self.COLORS:
                self.output_field.model().setData(idx, self.COLORS[output][0], QtCore.Qt.BackgroundColorRole)
                self.output_field.model().setData(idx, self.COLORS[output][1], QtCore.Qt.ForegroundRole)
            self.output_field.currentIndexChanged.connect(self.output_field.itemDelegate().update_color)
            self.output_field.itemDelegate().update_color()

        self.buttons = QtWidgets.QDialogButtonBox()
        self.buttons.addButton("Cancel", QtWidgets.QDialogButtonBox.RejectRole)
        self.buttons.addButton("Apply", QtWidgets.QDialogButtonBox.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        main_layout.addWidget(create_separator())
        output_form_layout = QtWidgets.QFormLayout()
        output_form_layout.setFormAlignment(QtCore.Qt.AlignRight)
        output_form_layout.setLabelAlignment(QtCore.Qt.AlignCenter)
        output_form_layout.setContentsMargins(2, 2, 10, 2)
        output_form_layout.addRow("Output", self.output_field)
        main_layout.addLayout(output_form_layout)
        main_layout.addWidget(self.buttons)

        self.accepted.connect(self.handle_accept)

    def get_textures(self):
        return self.input_fields.keys()

    def get_input_space(self, texture):
        value = self.input_fields[texture].currentText()
        if value not in self.input_spaces:
            return value
        return self.input_spaces[value]

    def get_output_space(self):
        return self.output_spaces[self.output_field.currentText()]

    def handle_accept(self):
        settings = QtCore.QSettings()
        settings.beginGroup('ocio_dialog')
        for key, input in self.input_fields.items():
            settings.setValue(os.path.basename(key), input.currentIndex())

    def showEvent(self, event):
        super(OCIOConvertUi, self).showEvent(event)
        screen_geometry = QtWidgets.QApplication.instance().desktop().screenGeometry(QtCore.QPoint())
        self.main_widget.adjustSize()
        self.scroll_area.setMinimumWidth(self.main_widget.sizeHint().width() * 1.05)
        self.scroll_area.setMinimumHeight(
            min(self.main_widget.sizeHint().height() * 1.05, screen_geometry.height() * 0.6))
        self.adjustSize()
        self.move(screen_geometry.width() * 0.5 - self.width() * 0.5,
                  screen_geometry.height() * 0.5 - self.height() * 0.5)

        settings = QtCore.QSettings()
        settings.beginGroup('ocio_dialog')
        for key, input in self.input_fields.items():
            value = settings.value(os.path.basename(key))
            if value:
                input.setCurrentIndex(int(value))
