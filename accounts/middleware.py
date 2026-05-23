from django.shortcuts import redirect

from .models import UserProfile

# paths that are always accessible regardless of profile status
_EXEMPT_PREFIXES = ('/accounts/', '/admin/')


# making our own middleware to intercept requests and make sure they have a user profile before proceeding
# https://docs.djangoproject.com/en/6.0/topics/http/middleware/
class RequireProfileMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            # if the user is authenticated but isn't trying to access an exempt endpoint and doesn't have a profile yet
            request.user.is_authenticated
            and not any(request.path.startswith(p) for p in _EXEMPT_PREFIXES)
            and not UserProfile.objects.filter(user=request.user).exists()
        ):
            # save where they were trying to go so we can send them there after setup
            request.session['next_after_setup'] = request.path
            # make them provide a computing ID first
            return redirect('accounts:add_computing_id')

        return self.get_response(request)
