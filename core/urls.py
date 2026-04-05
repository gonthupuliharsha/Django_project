from django.urls import path
from . import views

urlpatterns = [
    # Authentication
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # Main Dashboard
    path('', views.home, name='home'),
    path('devices-api/', views.devices_from_api, name='devices_api'),
    path('device/<int:device_id>/', views.device_metrics, name='device_metrics'),
    path('api/device/<int:device_id>/', views.api_device_metrics, name='api_device_metrics'),
    
    # User Management (Admin Only)
    path('user/create/', views.create_user, name='create_user'),
    path('user/edit/', views.edit_user, name='edit_user'),
    path('user/delete/', views.delete_user, name='delete_user'),
]
