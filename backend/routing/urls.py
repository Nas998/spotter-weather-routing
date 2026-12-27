from django.urls import path

from routing import views


urlpatterns = [
    path("places/", views.PlacesView.as_view()),
]
