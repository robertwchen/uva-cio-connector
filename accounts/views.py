from django.shortcuts import get_object_or_404, render, redirect
from django.views import View, generic
from .models import UserProfile
from django.http import Http404
from allauth.socialaccount.models import SocialAccount

class AddComputingIdView(View):
    # helper function for when an incoming request is not authenticated (authenticate, then redirect back here)
    def _login_redirect(self):
        return redirect('/accounts/google/login/?next=/accounts/computing_id/')

    def _profile_exists(self, user):
        return UserProfile.objects.filter(user=user).exists()

    def get(self, request):
        if not request.user.is_authenticated:
            return self._login_redirect()
        if self._profile_exists(request.user):
            return redirect('/')
        return render(request, "accounts/add_computing_id.html")

    # on a form submit
    def post(self, request):
        if not request.user.is_authenticated:
            return self._login_redirect()
        if self._profile_exists(request.user):
            return redirect('/')

        computing_id = request.POST.get('computing_id', '').strip().lower()
        # no computing id in form
        if not computing_id:
            return render(request, "accounts/add_computing_id.html", {'error': 'Computing ID is required.'})
        # computing id already exists in UserProfile table
        if UserProfile.objects.filter(computing_id=computing_id).exists():
            return render(request, "accounts/add_computing_id.html", {'error': f"Computing ID '{computing_id}' is already taken."})

        UserProfile.objects.create(
            user=request.user,
            first_name=request.user.first_name,
            last_name=request.user.last_name,
            email=request.user.email,
            computing_id=computing_id,
        )
        next_url = request.session.pop('next_after_setup', '/')
        return redirect(next_url)

class MyProfileRedirectView(View):
    # Keep backward-compatible route and redirect to the canonical profile URL with computing_id.
    def get(self, request):
        if not request.user.is_authenticated:
            return redirect('/accounts/google/login/?next=/accounts/profile/')

        profile = UserProfile.objects.filter(user=request.user).first()
        if not profile:
            return redirect('accounts:add_computing_id')

        return redirect('accounts:profile_detail', computing_id=profile.computing_id)


from django.contrib.auth import logout

# ProfileView: Handles display of user profile and missing profile case
class ProfileView(generic.TemplateView):
    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        computing_id = self.kwargs.get("computing_id", "").strip().lower()
        try:
            viewed_profile = UserProfile.objects.get(computing_id=computing_id)
        except UserProfile.DoesNotExist:
            # If profile is missing, show a friendly message in template
            context["profile_not_found"] = True
            context["search_context"] = "none"
            return context
        context["viewed_profile"] = viewed_profile
        viewed_social = SocialAccount.objects.filter(user=viewed_profile.user, provider='google').first()
        context["viewed_profile_picture"] = viewed_social.extra_data.get('picture') if viewed_social else None
        context["is_own_profile"] = (
            self.request.user.is_authenticated and viewed_profile.user_id == self.request.user.id
        )
        context["search_context"] = "none"
        return context

# DeleteProfileView: Handles deletion of user profile and logs out after deletion
class DeleteProfileView(View):
    def post(self, request, computing_id):
        if not request.user.is_authenticated:
            return redirect('/accounts/google/login/?next=/accounts/profile/')
        profile = get_object_or_404(UserProfile, computing_id=computing_id, user=request.user)
        profile.delete()
        logout(request)
        return redirect('/')
