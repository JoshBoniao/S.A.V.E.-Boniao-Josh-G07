from django.contrib.auth import views as auth_views
from django.urls import path
from .forms import StyledAuthenticationForm
from .views import PasswordChangePageView, ProfileUpdateView, ProfileView, RegisterView
from .views import (
    PasswordChangePageView, ProfileUpdateView, ProfileView, RegisterView,
    UserListView, UserRoleView,
)
urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=StyledAuthenticationForm,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("profile/edit/", ProfileUpdateView.as_view(), name="profile_edit"),
    path("password/change/", PasswordChangePageView.as_view(), name="password_change"),
    path("users/", UserListView.as_view(), name="user_list"),
    path("users/<int:pk>/role/", UserRoleView.as_view(), name="user_role"),
]