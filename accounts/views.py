from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView
from .forms import CustomUserCreationForm
from django.contrib import messages  
from django.contrib.auth import views as auth_views  
from django.contrib.auth.mixins import LoginRequiredMixin  
from django.contrib.messages.views import SuccessMessageMixin  
from django.db.models import Sum  
from django.views.generic import TemplateView, UpdateView  
from django.contrib.auth.views import PasswordChangeView
from .forms import ProfileForm, StyledPasswordChangeForm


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
