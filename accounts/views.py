from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView, TemplateView, UpdateView

from .forms import CustomUserCreationForm, ProfileForm, StyledPasswordChangeForm
from .models import CustomUser
from tracker.permissions import HouseholdAdminRequiredMixin

class RegisterView(CreateView):
    form_class = CustomUserCreationForm
    template_name = 'accounts/register.html'
    success_url = reverse_lazy("login")


class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        initials = (user.first_name[:1] + user.last_name[:1]) or user.username[:2]
        totals = user.usage_records.aggregate(kwh=Sum("kwh"), cost=Sum("cost"))
        context.update(
            full_name=user.get_full_name() or user.username,
            initials=initials.upper(),
            appliance_count=user.appliances.count(),
            record_count=user.usage_records.count(),
            total_kwh=totals["kwh"] or 0,
            total_cost=totals["cost"] or 0,
        )
        return context


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Edit your own profile. There is no id in the URL, so nobody can edit another user."""

    form_class = ProfileForm
    template_name = "accounts/account_form.html"
    success_url = reverse_lazy("profile")

    def get_object(self, queryset=None):
        return self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            page_title="Edit profile",
            page_intro="Your username and role cannot be changed here.",
            submit_label="Save changes",
            cancel_url=reverse_lazy("profile"),
        )
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Your profile was updated.")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please fix the errors below and try again.")
        return super().form_invalid(form)


class PasswordChangePageView(SuccessMessageMixin, auth_views.PasswordChangeView):
    form_class = StyledPasswordChangeForm
    template_name = "accounts/account_form.html"
    success_url = reverse_lazy("profile")
    success_message = "Your password was changed."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            page_title="Change password",
            page_intro="Enter your current password, then choose a new one.",
            submit_label="Change password",
            cancel_url=reverse_lazy("profile"),
        )
        return context

    def form_invalid(self, form):
        messages.error(self.request, "Please fix the errors below and try again.")
        return super().form_invalid(form)

class UserListView(HouseholdAdminRequiredMixin, ListView):
    """Administrator-only list of accounts, with a role selector for each."""
    model = CustomUser
    template_name = "accounts/users.html"
    paginate_by = 25

    def get_queryset(self):
        return CustomUser.objects.annotate(
            appliance_total=Count("appliances", distinct=True),
            record_total=Count("usage_records", distinct=True),
        ).order_by("username")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["roles"] = CustomUser.Role.choices
        return context


class UserRoleView(HouseholdAdminRequiredMixin, View):
    """Changes one account's role. POST only."""
    http_method_names = ["post"]

    def post(self, request, pk):
        target = get_object_or_404(CustomUser, pk=pk)
        new_role = request.POST.get("role", "")
        valid_roles = {value for value, _label in CustomUser.Role.choices}
        if new_role not in valid_roles:
            messages.error(request, "Choose a valid role.")
        elif target.pk == request.user.pk:
            messages.error(request, "You cannot change your own role.")
        elif target.is_superuser:
            messages.error(
                request, "A superuser's access is managed in the Django admin site."
            )
        elif target.role == new_role:
            messages.info(request, f"{target.username} already has that role.")
        else:
            target.role = new_role
            target.save(update_fields=["role"])
            messages.success(
                request,
                f"{target.username} is now a {target.get_role_display()}.",
            )
        return redirect("user_list")