from django.urls import path

from . import views

urlpatterns = [
    path("appliances/", views.ApplianceListView.as_view(), name="appliance_list"),
    path("appliances/new/", views.ApplianceCreateView.as_view(), name="appliance_create"),
    path("appliances/<int:pk>/edit/", views.ApplianceUpdateView.as_view(), name="appliance_update"),
    path("appliances/<int:pk>/delete/", views.ApplianceDeleteView.as_view(), name="appliance_delete"),
]