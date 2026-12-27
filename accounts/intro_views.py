from django.shortcuts import render, redirect


def intro_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    return render(request, 'intro.html')
