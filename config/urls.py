"""
URL configuration for config project.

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
from django.urls import path, include
from bathhouse import views as bathhouse_views
from django.http import HttpResponse

urlpatterns = [
    path("admin/", admin.site.urls),
    path('', bathhouse_views.home, name='home'),
    path("", include("booking.urls")),
    path("robots.txt", bathhouse_views.robots_txt, name="robots_txt"),
    path("sitemap.xml", bathhouse_views.sitemap_xml, name="sitemap_xml"),
    path(
        "yandex_78c9ca7eb64d3c29.html",
        lambda request: HttpResponse(
            "<html><head><meta http-equiv=\"Content-Type\" "
            "content=\"text/html; charset=UTF-8\"></head>"
            "<body>Verification: 78c9ca7eb64d3c29</body></html>",
            content_type="text/html; charset=UTF-8",
        ),
    ),
]
