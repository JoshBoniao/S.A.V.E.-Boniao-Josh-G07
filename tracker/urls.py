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
]