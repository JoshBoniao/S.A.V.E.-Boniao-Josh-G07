from django.shortcuts import render
from django.views.generic import CreateView, DeleteView, ListView, UpdateView
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from .forms import ApplianceForm
from .models import Appliance, Category
from django.utils import timezone
from .forms import ElectricityRateForm
from .models import ElectricityRate
from .permissions import (
    HouseholdAdminRequiredMixin,
    OwnerScopedMixin,
    is_household_admin,
)

class QuerystringMixin:
    """Adds `querystring` (current filters without ?page=) for pagination links."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        context["querystring"] = params.urlencode()
        context["show_owner"] = is_household_admin(self.request.user)
        return context

class FormPageMixin:
    """Gives the shared form.html template its title, button label and cancel link."""

    template_name = "tracker/form.html"
    page_title = ""
    page_intro = ""
    submit_label = "Save"
    cancel_url = None
    success_message = ""
    owner_attr = "owner"
    pass_owner = True  # forms for appliances/usage need to know whose record it is

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.pass_owner:
            obj = getattr(self, "object", None)
            kwargs["owner"] = getattr(obj, self.owner_attr) if obj else self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            page_title=self.page_title,
            page_intro=self.page_intro,
            submit_label=self.submit_label,
            cancel_url=self.cancel_url,
        )
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, self.success_message.format(obj=self.object))
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please fix the errors below and try again.")
        return super().form_invalid(form)


class DeletePageMixin:
    template_name = "tracker/confirm_delete.html"
    delete_label = "Record"
    cancel_url = None

    def get_warning(self):
        return ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            delete_label=self.delete_label,
            cancel_url=self.cancel_url,
            warning=self.get_warning(),
        )
        return context

    def form_valid(self, form):
        description = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, f"{self.delete_label} “{description}” was deleted.")
        return response


class ApplianceListView(QuerystringMixin, OwnerScopedMixin, ListView):
    model = Appliance
    template_name = "tracker/appliance_list.html"
    paginate_by = 10

    def get_queryset(self):
        queryset = super().get_queryset().select_related("category", "owner")
        query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "")
        if query:
            queryset = queryset.filter(name__icontains=query)
        if category.isdigit():
            queryset = queryset.filter(category_id=int(category))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        context["q"] = self.request.GET.get("q", "")
        context["selected_category"] = self.request.GET.get("category", "")
        return context


class ApplianceCreateView(FormPageMixin, LoginRequiredMixin, CreateView):
    model = Appliance
    form_class = ApplianceForm
    page_title = "Add appliance"
    page_intro = "Record the appliance and its power rating (check the label on the unit)."
    submit_label = "Save appliance"
    cancel_url = reverse_lazy("appliance_list")
    success_message = "Appliance “{obj}” was added."

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("appliance_list")


class ApplianceUpdateView(FormPageMixin, OwnerScopedMixin, UpdateView):
    model = Appliance
    form_class = ApplianceForm
    page_title = "Edit appliance"
    page_intro = "Changing the power rating affects new usage records only; past records keep their saved kWh and cost."
    submit_label = "Save changes"
    cancel_url = reverse_lazy("appliance_list")
    success_message = "Appliance “{obj}” was updated."

    def get_success_url(self):
        return reverse("appliance_list")


class ApplianceDeleteView(DeletePageMixin, OwnerScopedMixin, DeleteView):
    model = Appliance
    delete_label = "Appliance"
    cancel_url = reverse_lazy("appliance_list")
    success_url = reverse_lazy("appliance_list")

class RateListView(QuerystringMixin, HouseholdAdminRequiredMixin, ListView):
    model = ElectricityRate
    template_name = "tracker/rate_list.html"
    paginate_by = 10

    def get_queryset(self):
        return super().get_queryset().select_related("created_by")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["has_rates"] = ElectricityRate.objects.exists()
        context["default_rate"] = ElectricityRate.for_date(timezone.localdate())
        return context


class RateFormMixin(FormPageMixin, HouseholdAdminRequiredMixin):
    model = ElectricityRate
    form_class = ElectricityRateForm
    cancel_url = reverse_lazy("rate_list")
    pass_owner = False

    def get_success_url(self):
        return reverse("rate_list")


class RateCreateView(RateFormMixin, CreateView):
    page_title = "Add electricity rate"
    page_intro = "The rate applies to usage on or after the effective date. Past usage records keep the rate they were saved with."
    submit_label = "Save rate"
    success_message = "Rate {obj} was added."

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class RateUpdateView(RateFormMixin, UpdateView):
    page_title = "Edit electricity rate"
    page_intro = "Existing usage records keep the rate they were saved with. Re-save a record to apply a new rate."
    submit_label = "Save changes"
    success_message = "Rate {obj} was updated."


class RateDeleteView(DeletePageMixin, HouseholdAdminRequiredMixin, DeleteView):
    model = ElectricityRate
    delete_label = "Rate"
    cancel_url = reverse_lazy("rate_list")
    success_url = reverse_lazy("rate_list")