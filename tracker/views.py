from django.shortcuts import render
from django.views.generic import CreateView, DeleteView, ListView, UpdateView
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from .forms import ApplianceForm, ElectricityRateForm, UsageFilterForm, UsageRecordForm, ReportFilterForm
from .models import Appliance, Category, ElectricityRate, UsageRecord
from django.utils import timezone
from django.views.generic import DetailView
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import DecimalField, F, OuterRef, Subquery, Count, Sum
from django.db.models.functions import Coalesce, TruncMonth, TruncYear
from django.views.generic import TemplateView
from django.db import transaction
from .permissions import (
    HouseholdAdminRequiredMixin,
    OwnerScopedMixin,
    is_household_admin,
)

User = get_user_model()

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
    page_intro = ("Changing the power rating also recalculates this "
                  "appliance's saved kWh and cost. Each record keeps its rate.")
    submit_label = "Save changes"
    cancel_url = reverse_lazy("appliance_list")
    success_message = "Appliance “{obj}” was updated."

    def form_valid(self, form):
        watts_changed = "power_watts" in form.changed_data
        with transaction.atomic():
            response = super().form_valid(form)
            count = self.object.recalculate_usage() if watts_changed else 0
        if count:
            messages.info(
                self.request,
                f"{count} saved usage record{'s were' if count != 1 else ' was'} "
                "recalculated with the new power rating.",
            )
        return response

    def get_success_url(self):
        return reverse("appliance_list")


class ApplianceDeleteView(DeletePageMixin, OwnerScopedMixin, DeleteView):
    model = Appliance
    delete_label = "Appliance"
    cancel_url = reverse_lazy("appliance_list")
    success_url = reverse_lazy("appliance_list")
    def get_warning(self):
        count = self.object.usage_records.count()
        if count:
            return f"this will also delete its {count} usage record{'s' if count != 1 else ''}."
        return ""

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

class ApplianceDetailView(OwnerScopedMixin, DetailView):
    model = Appliance
    template_name = "tracker/appliance_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related("category", "owner")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usage = self.object.usage_records.all()
        context["totals"] = usage.aggregate(
            kwh=Sum("kwh"), cost=Sum("cost"), records=Count("id")
        )
        context["recent_usage"] = usage[:10]
        return context


class UsageListView(QuerystringMixin, OwnerScopedMixin, ListView):
    model = UsageRecord
    owner_field = "user"
    template_name = "tracker/usage_list.html"
    paginate_by = 10

    def get_queryset(self):
        queryset = super().get_queryset().select_related("appliance", "appliance__category", "user")
        self.filter_form = UsageFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            data = self.filter_form.cleaned_data
            if data.get("q"):
                queryset = queryset.filter(appliance__name__icontains=data["q"].strip())
            if data.get("category"):
                queryset = queryset.filter(appliance__category=data["category"])
            if data.get("date_from"):
                queryset = queryset.filter(usage_date__gte=data["date_from"])
            if data.get("date_to"):
                queryset = queryset.filter(usage_date__lte=data["date_to"])
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context["totals"] = self.object_list.aggregate(
            kwh=Sum("kwh"), cost=Sum("cost"), records=Count("id")
        )
        return context


class UsageCreateView(FormPageMixin, LoginRequiredMixin, CreateView):
    model = UsageRecord
    form_class = UsageRecordForm
    owner_attr = "user"
    page_title = "Log usage"
    page_intro = "Enter how many hours the appliance ran. kWh and cost are calculated for you."
    submit_label = "Save usage"
    cancel_url = reverse_lazy("usage_list")
    success_message = "Usage for “{obj}” was saved."

    def get_initial(self):
        initial = super().get_initial()
        appliance_id = self.request.GET.get("appliance", "")
        if appliance_id.isdigit():
            initial["appliance"] = appliance_id
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not Appliance.objects.filter(owner=self.request.user).exists():
            context["notice"] = "You need at least one appliance before you can log usage."
            context["notice_url"] = reverse("appliance_create")
            context["notice_link"] = "Add an appliance"
        return context

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("usage_list")


class UsageUpdateView(FormPageMixin, OwnerScopedMixin, UpdateView):
    model = UsageRecord
    owner_field = "user"
    owner_attr = "user"
    form_class = UsageRecordForm
    page_title = "Edit usage"
    page_intro = "kWh and cost are recalculated using the rate in force on the date used."
    submit_label = "Save changes"
    cancel_url = reverse_lazy("usage_list")
    success_message = "Usage for “{obj}” was updated."

    def get_success_url(self):
        return reverse("usage_list")


class UsageDeleteView(DeletePageMixin, OwnerScopedMixin, DeleteView):
    model = UsageRecord
    owner_field = "user"
    delete_label = "Usage record"
    cancel_url = reverse_lazy("usage_list")
    success_url = reverse_lazy("usage_list")

class UserListView(QuerystringMixin, HouseholdAdminRequiredMixin, ListView):
    model = User
    template_name = "tracker/user_list.html"
    paginate_by = 15

    def get_queryset(self):
        money = DecimalField(max_digits=14, decimal_places=4)

        def total(field):
            return Coalesce(
                Subquery(
                    UsageRecord.objects.filter(user=OuterRef("pk"))
                    .values("user")
                    .annotate(total=Sum(field))
                    .values("total"),
                    output_field=money,
                ),
                0,
                output_field=money,
            )

        return (
            super()
            .get_queryset()
            .annotate(
                appliance_count=Count("appliances", distinct=True),
                total_kwh=total("kwh"),
                total_cost=total("cost"),
            )
            .order_by("username")
        )


class ReportView(LoginRequiredMixin, TemplateView):
    template_name = "tracker/report.html"
    PERIODS = {
        "daily": ("Daily", "M d, Y"),
        "monthly": ("Monthly", "F Y"),
        "yearly": ("Yearly", "Y"),
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        period = self.request.GET.get("period", "monthly")
        if period not in self.PERIODS:
            period = "monthly"

        records = UsageRecord.objects.all()
        if not is_household_admin(self.request.user):
            records = records.filter(user=self.request.user)

        form = ReportFilterForm(self.request.GET or None)
        if form.is_valid():
            if form.cleaned_data.get("category"):
                records = records.filter(appliance__category=form.cleaned_data["category"])
            if form.cleaned_data.get("date_from"):
                records = records.filter(usage_date__gte=form.cleaned_data["date_from"])
            if form.cleaned_data.get("date_to"):
                records = records.filter(usage_date__lte=form.cleaned_data["date_to"])

        bucket = {
            "daily": F("usage_date"),
            "monthly": TruncMonth("usage_date"),
            "yearly": TruncYear("usage_date"),
        }[period]
        rows = (
            records.annotate(period=bucket)
            .values("period")
            .annotate(kwh=Sum("kwh"), cost=Sum("cost"), records=Count("id"))
            .order_by("-period")[:366]
        )
        by_appliance = list(
            records.values("appliance_id", "appliance__name", "appliance__category__name", "user__username")
            .annotate(kwh=Sum("kwh"), cost=Sum("cost"))
            .order_by("-cost", "appliance__name")
        )
        totals = records.aggregate(kwh=Sum("kwh"), cost=Sum("cost"), records=Count("id"))
        total_cost = totals["cost"] or Decimal(0)
        for item in by_appliance:
            item["share"] = (item["cost"] / total_cost * 100) if total_cost else Decimal(0)

        context.update(
            period=period,
            periods=[(key, label) for key, (label, _) in self.PERIODS.items()],
            date_format=self.PERIODS[period][1],
            period_label=self.PERIODS[period][0],
            filter_form=form,
            rows=list(rows),
            by_appliance=by_appliance,
            totals=totals,
            show_owner=is_household_admin(self.request.user),
            querystring=self._querystring_without("period"),
        )
        return context

    def _querystring_without(self, key):
        params = self.request.GET.copy()
        params.pop(key, None)
        return params.urlencode()

class ReportView(LoginRequiredMixin, TemplateView):
    template_name = "tracker/report.html"

    PERIODS = {
        "daily": ("Daily", "M d, Y"),
        "monthly": ("Monthly", "F Y"),
        "yearly": ("Yearly", "Y"),
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        period = self.request.GET.get("period", "monthly")
        if period not in self.PERIODS:
            period = "monthly"

        records = UsageRecord.objects.all()
        if not is_household_admin(self.request.user):
            records = records.filter(user=self.request.user)

        form = ReportFilterForm(self.request.GET or None)
        if form.is_valid():
            if form.cleaned_data.get("category"):
                records = records.filter(appliance__category=form.cleaned_data["category"])
            if form.cleaned_data.get("date_from"):
                records = records.filter(usage_date__gte=form.cleaned_data["date_from"])
            if form.cleaned_data.get("date_to"):
                records = records.filter(usage_date__lte=form.cleaned_data["date_to"])

        bucket = {
            "daily": F("usage_date"),
            "monthly": TruncMonth("usage_date"),
            "yearly": TruncYear("usage_date"),
        }[period]
        rows = (
            records.annotate(period=bucket)
            .values("period")
            .annotate(kwh=Sum("kwh"), cost=Sum("cost"), records=Count("id"))
            .order_by("-period")[:366]
        )
        by_appliance = list(
            records.values("appliance_id", "appliance__name",
                           "appliance__category__name", "user__username")
            .annotate(kwh=Sum("kwh"), cost=Sum("cost"))
            .order_by("-cost", "appliance__name")
        )
        totals = records.aggregate(kwh=Sum("kwh"), cost=Sum("cost"), records=Count("id"))
        total_cost = totals["cost"] or Decimal(0)
        for item in by_appliance:
            item["share"] = (item["cost"] / total_cost * 100) if total_cost else Decimal(0)

        params = self.request.GET.copy()
        params.pop("period", None)
        context.update(
            period=period,
            periods=[(key, label) for key, (label, _) in self.PERIODS.items()],
            date_format=self.PERIODS[period][1],
            period_label=self.PERIODS[period][0],
            filter_form=form,
            rows=list(rows),
            by_appliance=by_appliance,
            totals=totals,
            show_owner=is_household_admin(self.request.user),
            querystring=params.urlencode(),
        )
        return context