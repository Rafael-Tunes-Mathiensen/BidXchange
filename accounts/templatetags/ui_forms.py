"""Presentation helpers shared by the server-rendered public and workspace UI."""

from django import forms, template
from django.contrib.messages import constants as message_levels
from django.template.loader import render_to_string

register = template.Library()


class _BootstrapChoiceMixin:
    def render(self, name, value, attrs=None, renderer=None):
        return render_to_string(
            "ui/widgets/choices.html", self.get_context(name, value, attrs)
        )


class _BootstrapCheckboxes(_BootstrapChoiceMixin, forms.CheckboxSelectMultiple):
    pass


class _BootstrapRadios(_BootstrapChoiceMixin, forms.RadioSelect):
    pass


@register.filter
def bootstrap_field(field):
    """Style a bound widget without mutating the form or its validation rules."""
    widget = field.field.widget
    if widget.is_hidden:
        return field.as_widget()
    if isinstance(widget, forms.CheckboxSelectMultiple):
        widget = _BootstrapCheckboxes(attrs=widget.attrs, choices=widget.choices)
    elif isinstance(widget, forms.RadioSelect):
        widget = _BootstrapRadios(attrs=widget.attrs, choices=widget.choices)
    if isinstance(
        widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)
    ):
        control_class = "form-check-input"
    elif isinstance(widget, forms.Select):
        control_class = "form-select"
    elif getattr(widget, "input_type", None) == "range":
        control_class = "form-range"
    else:
        control_class = "form-control"
    classes = dict.fromkeys(widget.attrs.get("class", "").split())
    classes[control_class] = None
    attrs = {}
    if field.errors:
        classes["is-invalid"] = None
        attrs["aria-invalid"] = "true"
    attrs["class"] = " ".join(classes)
    return field.as_widget(widget=widget, attrs=attrs)


@register.filter
def bootstrap_message_tone(message):
    """Map Django severity independently of optional extra message tags."""
    return {
        message_levels.DEBUG: "secondary",
        message_levels.INFO: "info",
        message_levels.SUCCESS: "success",
        message_levels.WARNING: "warning",
        message_levels.ERROR: "danger",
    }.get(message.level, "info")
