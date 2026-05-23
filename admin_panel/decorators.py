from functools import wraps
from django.http import HttpResponseForbidden
from django.shortcuts import redirect

# decorator function to add onto existing view methods and check if the person logged in is an admin
# if they are not authenticated, they must log in
# if they are authenticated but not an admin, they get 403 forbidden
def user_admin_required(view_func):
    @wraps(view_func)
    def wrapper(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('account_login')
        
        profile = getattr(request.user, 'userprofile', None)
        if not profile or profile.role != 'user_admin':
            return HttpResponseForbidden('Request denied, you must be a user administrator.')
        
        return view_func(self, request, *args, **kwargs)
    return wrapper
