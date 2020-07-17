"""
.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

from flask import Markup, escape

from kabaret.app import resources


class SmksHTMLField(object):

    def __init__(self, oid, label, type="div"):
        super(SmksHTMLField, self).__init__()
        self.oid = oid
        self.label = label
        self.type = type

    def extra_attributes(self):
        return ""

    def template(self):
        return \
            """
            <%(type)s class="kabaret_field kabaret_%(type)s" id="%(oid)s" %(extra_attributes)s>
            %(label)s
            </%(type)s>
            """

    def html(self):
        self_dict = self.__dict__.copy()
        self_dict.update(extra_attributes=self.extra_attributes())
        return Markup(self.template() % self_dict)


class SmksHTMLFormField(SmksHTMLField):

    def __init__(self, oid, label, getter, ui_config):
        super(SmksHTMLFormField, self).__init__(oid, label, "input")
        self.ui_config = ui_config
        self.input_type = ""
        self.getter = getter
        self.current_value = ''

    def template(self):
        template = [
            """
            <div class="kabaret_field kabaret_%(type)s">
            <label for="%(oid)s">
            """,
            "<span> %(label)s</span>" if self.label else ""
        ]

        if self.ui_config.get('editor_type') != "label":
            template.append("<%(type)s type=\"%(input_type)s\" name=\"%(oid)s\" value=\"%(current_value)s\" />")
        else:
            template.append("%(current_value)s")
        template.append(
            """
            </label>
            </div>
            """
        )
        return ''.join(template)

    def html(self):
        self.current_value = str(self.getter())
        return super(SmksHTMLFormField, self).html()


class SmksHTMLButton(SmksHTMLField):

    def __init__(self, oid, label, ui_config):
        super(SmksHTMLButton, self).__init__(oid, label, "button")
        self.ui_config = ui_config
        self.icon = ''
        self.run_script = \
            """
            var data = {
                button: '',
                oid: '%s'
            };
            var options = {
                method:'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            };
            fetch('/flow/run_action', options).then(function(res) {
                  if (res.ok) 
                    return res.json();
                  else
                    throw new Error('HTTP error, status = ' + res.status);
                }).then(function(json) {
                    console.log(json);
                });
            """ % oid

    def template(self):
        return \
            """
            <%(type)s class="kabaret_field kabaret_%(type)s" id="%(oid)s" %(extra_attributes)s>
            <img src='%(icon)s'/>
            %(label)s
            </%(type)s>
            """

    def html(self):
        icon = self.ui_config.get('icon', 'object')
        if isinstance(icon, tuple):
            icon = resources.get(*icon)
        else:
            icon = resources.get('icons.flow', icon)
        self.icon = '/resource/%s' % icon.replace('\\', '/')
        return super(SmksHTMLButton, self).html()

    def extra_attributes(self):
        return "onClick=\"%s\"" % self.run_script.replace("\n", " ").replace("  ", " ").replace('"', '\\"')
