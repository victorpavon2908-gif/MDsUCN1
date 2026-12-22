# appOne/decorators.py
from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps

def admin_required(view_func):
    """
    Decorador para restringir herramientas administrativas globales al superusuario.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
            
        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)
            
        messages.error(request, "No tienes permisos para acceder a esta sección.")
        return redirect('dashboard')
        
    return _wrapped_view