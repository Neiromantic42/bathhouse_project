from django.shortcuts import render
from django.http import HttpResponse
from django.utils import timezone


def home(request):
    return render(request, "bathhouse/home_bathhouse.html")


def robots_txt(request):
    content = """User-agent: *
Allow: /

Sitemap: https://banya-laishevo.ru/sitemap.xml
"""
    return HttpResponse(content, content_type="text/plain")


def sitemap_xml(request):
    lastmod = timezone.now().date().isoformat()
    content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>https://banya-laishevo.ru/</loc>
        <lastmod>{lastmod}</lastmod>
        <changefreq>monthly</changefreq>
        <priority>1.0</priority>
    </url>
</urlset>
"""
    return HttpResponse(content, content_type="application/xml")
