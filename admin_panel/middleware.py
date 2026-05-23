from django.shortcuts import redirect

# paths specifically for user admins
_USER_ADMIN_PATHS = ('/admin-panel/', '/admin-panel/users/')

# user admins can ONLY access the admin dashboard and the endpoint to change a user's role
class UserAdminRedirectMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            profile = getattr(request.user, 'userprofile', None)
            
            # if user is an admin
            if profile and profile.role == 'user_admin':
                # allow access only to admin-specific paths and logout
                is_admin_path = any(request.path.startswith(p) for p in _USER_ADMIN_PATHS)
                is_logout = request.path.startswith('/accounts/') and 'logout' in request.path
                
                # force them where they can only go
                if not is_admin_path and not is_logout and not request.path.startswith('/admin/'):
                    return redirect('admin_panel:dashboard')

        return self.get_response(request)
