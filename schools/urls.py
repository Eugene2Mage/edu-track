from django.urls import path

from . import views

app_name = 'schools'

urlpatterns = [
    path('profile/', views.school_profile, name='school_profile'),
    path('profile/edit/', views.school_edit, name='school_edit'),
    path('profile/<int:pk>/edit/', views.school_edit, name='school_edit_selected'),
    path('<slug:resource>/', views.structure_list, name='structure_list'),
    path('<slug:resource>/create/', views.structure_form, name='structure_create'),
    path('<slug:resource>/<int:pk>/edit/', views.structure_form, name='structure_edit'),
    path('<slug:resource>/<int:pk>/status/', views.toggle_active, name='structure_toggle'),
]
