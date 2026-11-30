from django import forms
from .models import ElectricityRate
from .models import Appliance


class StyledFormMixin:
    def style_fields(self):
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "field-input")


class ApplianceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Appliance
        fields = ["name", "category", "power_watts"]
        labels = {"name": "Appliance name", "power_watts": "Power rating (watts)"}
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g. Living room TV"}),
            "power_watts": forms.NumberInput(
                attrs={"placeholder": "e.g. 120", "step": "0.01", "min": "0.01"}
            ),
        }

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.fields["category"].empty_label = "Choose a category"
        self.style_fields()

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if not name:
            raise forms.ValidationError("Enter an appliance name.")
        duplicate = Appliance.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance.pk:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise forms.ValidationError("You already have an appliance with this name.")
        return name

class ElectricityRateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ElectricityRate
        fields = ["rate_per_kwh", "effective_date"]
        labels = {"rate_per_kwh": "Rate per kWh (PHP)", "effective_date": "Effective from"}
        widgets = {
            "rate_per_kwh": forms.NumberInput(
                attrs={"placeholder": "e.g. 12.50", "step": "0.0001", "min": "0.0001"}
            ),
            "effective_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()