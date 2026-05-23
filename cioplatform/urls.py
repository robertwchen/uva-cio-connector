"""
URL configuration for cioplatform project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

_to_login = RedirectView.as_view(url='/accounts/login/', permanent=False)

urlpatterns = [
    path("", include("cios.urls")),       # send root URLs to the cios app
    path("accounts/", include("accounts.urls")),  # accounts app for computing ID setup
    path("admin-panel/", include("admin_panel.urls")),  # admin panel for user administrators

    # force redirect from these unused endpoints that come with allauth to /accounts/login
    path('accounts/signup/', _to_login),
    path('accounts/inactive/', _to_login),
    path('accounts/reauthenticate/', _to_login),
    path('accounts/email/', _to_login),
    path('accounts/confirm-email/', _to_login),
    path('accounts/password/change/', _to_login),
    path('accounts/password/set/', _to_login),
    path('accounts/password/reset/', _to_login),
    path('accounts/login/code/confirm/', _to_login),
    path('accounts/social/login/cancelled/', _to_login),
    path('accounts/social/login/error/', _to_login),
    path('accounts/social/signup/', _to_login),
    path('accounts/social/connections/', _to_login),
    path('accounts/3rdparty/', _to_login),
    path('accounts/google/login', _to_login),
    path('accounts/login', _to_login),
    path('accounts/logout', _to_login),
    path('accounts/', _to_login),

    path("messaging/", include("messaging.urls")),

    # allauth (login, logout, and Google OAuth flow)
    path('accounts/', include('allauth.urls')),
    path('admin/', admin.site.urls),
]
