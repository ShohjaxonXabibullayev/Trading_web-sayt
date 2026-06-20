from django.urls import path
from . import views

app_name = "competitions"

urlpatterns = [
    path('', views.CompetitionListView.as_view(), name='competition-list'),
    path('<int:pk>/', views.CompetitionDetailView.as_view(), name='competition-detail'),
    path('my-registrations/', views.MyCompetitionRegistrationsView.as_view(), name='my-registrations'),
]
