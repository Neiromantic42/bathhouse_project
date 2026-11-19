from django.shortcuts import render

def home(request):
    return render(request, "bathhouse/home_bathhouse.html")