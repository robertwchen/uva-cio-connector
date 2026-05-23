# https://djangocentral.com/how-to-create-custom-context-processors-in-django/
# custom context processor that helps provide the Google login profile picture to all templates
# similar concept to useContext() hook in react

from allauth.socialaccount.models import SocialAccount

def profile_picture(request):
    # anytime we receive an authenticated request
    if request.user.is_authenticated:
        # find the first user who matches the user from the request
        social = SocialAccount.objects.filter(user=request.user, provider='google').first()
        if social:
            # if there is a match, provide their profile picture as context
            return {'profile_picture': social.extra_data.get('picture')}
    return {}