from django import forms
from .models import ElectricityRate
from .models import Appliance
from django.utils import timezone
from .models import Category, UsageRecord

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

class UsageRecordForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = UsageRecord
        fields = ["appliance", "usage_date", "hours_used"]
        labels = {"usage_date": "Date used", "hours_used": "Hours used"}
        widgets = {
            "usage_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "hours_used": forms.NumberInput(
                attrs={"placeholder": "e.g. 4.5", "step": "0.25", "min": "0.01", "max": "24"}
            ),
        }

    def __init__(self, *args, owner=None, all_households=False, **kwargs):
        super().__init__(*args, **kwargs)
        if all_households:
            self.fields["appliance"].queryset = Appliance.objects.select_related(
                "category", "owner"
            ).order_by("owner__username", "name")
            self.fields["appliance"].label_from_instance = (
                lambda a: f"{a.name} ({a.owner.username})"
            )
        else:
            self.fields["appliance"].queryset = Appliance.objects.filter(
                owner=owner
            ).select_related("category")
        self.fields["appliance"].empty_label = "Choose an appliance"
        self.fields["usage_date"].widget.attrs["max"] = timezone.localdate().isoformat()
        self.style_fields()

    def clean_usage_date(self):
        usage_date = self.cleaned_data["usage_date"]
        if usage_date > timezone.localdate():
            raise forms.ValidationError("The date cannot be in the future.")
        if ElectricityRate.get_for_date(usage_date) is None:
            raise forms.ValidationError("No electricity rate is in force for this date.")
        return usage_date


class UsageFilterForm(StyledFormMixin, forms.Form):
    q = forms.CharField(required=False, label="Appliance", widget=forms.TextInput(attrs={"placeholder": "Search by appliance name"}))
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(), required=False, empty_label="All categories"
    )
    date_from = forms.DateField(required=False, label="From", widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, label="To", widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("date_from"), cleaned.get("date_to")
        if start and end and start > end:
            raise forms.ValidationError("“From” must be on or before “To”.")
        return cleaned

class ReportFilterForm(UsageFilterForm):
    """Same date filters as the usage list, without the text search."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        del self.fields["q"]