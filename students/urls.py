from django.urls import path

from . import views

app_name = 'students'

urlpatterns = [
    path('', views.student_list, name='student_list'),
    path('register/', views.student_create, name='student_create'),
    path('<int:pk>/photo/', views.student_photo, name='student_photo'),
    path('<int:pk>/', views.student_profile, name='student_profile'),
    path('<int:pk>/edit/', views.student_edit, name='student_edit'),
    path('<int:pk>/status/', views.student_toggle_status, name='student_toggle_status'),
    path('<int:pk>/placement/', views.student_change_placement, name='student_change_placement'),
]
