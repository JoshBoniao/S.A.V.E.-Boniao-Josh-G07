from django.urls import path

from . import views

urlpatterns = [
    path("appliances/", views.ApplianceListView.as_view(), name="appliance_list"),
    path("appliances/new/", views.ApplianceCreateView.as_view(), name="appliance_create"),
    path("appliances/<int:pk>/edit/", views.ApplianceUpdateView.as_view(), name="appliance_update"),
    path("appliances/<int:pk>/delete/", views.ApplianceDeleteView.as_view(), name="appliance_delete"),
    path("rates/", views.RateListView.as_view(), name="rate_list"),
    path("rates/new/", views.RateCreateView.as_view(), name="rate_create"),
    path("rates/<int:pk>/edit/", views.RateUpdateView.as_view(), name="rate_update"),
    path("rates/<int:pk>/delete/", views.RateDeleteView.as_view(), name="rate_delete"),
    path("appliances/<int:pk>/", views.ApplianceDetailView.as_view(), name="appliance_detail"),
    path("usage/", views.UsageListView.as_view(), name="usage_list"),
    path("usage/new/", views.UsageCreateView.as_view(), name="usage_create"),
    path("usage/<int:pk>/edit/", views.UsageUpdateView.as_view(), name="usage_update"),
    path("usage/<int:pk>/delete/", views.UsageDeleteView.as_view(), name="usage_delete"),
    path("reports/", views.ReportView.as_view(), name="report"),
]