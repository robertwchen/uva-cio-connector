from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.db.models import Q
from django.contrib import messages
from accounts.models import UserProfile
from cios.models import CIO, ExecMember
from .decorators import user_admin_required

ROLE_TITLE_MAX_LENGTH = 200

# displays all non-admin users to a logged in admin to view and modify their roles
class UserAdminDashboardView(View):
    @user_admin_required
    def get(self, request):
        # get the query from the request
        search_query = request.GET.get('q', '').strip()
        
        # grab all non-admin users
        users = UserProfile.objects.exclude(role='user_admin').order_by('computing_id')
        cios = CIO.objects.none()
        
        # filter by search query
        if search_query:
            users = users.filter(
                Q(computing_id__icontains=search_query) |
                Q(first_name__icontains=search_query) |
                Q(last_name__icontains=search_query) |
                Q(email__icontains=search_query)
            )

            cios = CIO.objects.filter(
                name__icontains=search_query
            ).select_related('created_by').prefetch_related('exec_members__user_profile').order_by('name')
        
        context = {
            # the users who return from the query
            'users': users,
            # matching cios for the same query
            'cios': cios,
            # the search query
            'search_query': search_query,
            # the admin currently logged in
            'user': request.user,
        }

        # now pass the context back on the dashboard page
        return render(request, 'admin_panel/admin_dashboard.html', context)


# when we want to change the role of a specific user
class ChangeUserRoleView(View):    
    @user_admin_required
    def get(self, request, computing_id):
        user_profile = get_object_or_404(UserProfile, computing_id=computing_id)        
        if user_profile.role == 'user_admin':
            return redirect('admin_panel:dashboard')
        
        exec_memberships = ExecMember.objects.filter(user_profile=user_profile).select_related('cio')
        current_cio_ids = set(exec_memberships.values_list('cio_id', flat=True))
        available_cios = CIO.objects.exclude(id__in=current_cio_ids).order_by('name')

        context = {
            'user_profile': user_profile,
            'exec_memberships': exec_memberships,
            'available_cios': available_cios,
            'user': request.user,
        }
        return render(request, 'admin_panel/change_user_role.html', context)


class AddExecMembershipView(View):
    @user_admin_required
    def post(self, request, computing_id):
        user_profile = get_object_or_404(UserProfile, computing_id=computing_id)
        if user_profile.role == 'user_admin':
            return redirect('admin_panel:dashboard')

        cio_id = request.POST.get('cio_id', '').strip()
        role_title = request.POST.get('role_title', '').strip()

        if not cio_id:
            messages.error(request, 'Please select a CIO before adding a role.')
            return redirect('admin_panel:change_user_role', computing_id=computing_id)

        if not role_title:
            messages.error(request, 'Role title cannot be blank.')
            return redirect('admin_panel:change_user_role', computing_id=computing_id)

        if len(role_title) > ROLE_TITLE_MAX_LENGTH:
            messages.error(
                request,
                f'Role title is too long ({len(role_title)} characters). Please keep it under {ROLE_TITLE_MAX_LENGTH} characters.',
            )
            return redirect('admin_panel:change_user_role', computing_id=computing_id)

        try:
            cio = CIO.objects.get(pk=cio_id)
        except (CIO.DoesNotExist, ValueError):
            messages.error(request, 'The selected CIO no longer exists. Please choose another.')
            return redirect('admin_panel:change_user_role', computing_id=computing_id)

        if ExecMember.objects.filter(cio=cio, user_profile=user_profile).exists():
            messages.warning(request, f'{user_profile.first_name or user_profile.computing_id} is already an exec of {cio.name}.')
            return redirect('admin_panel:change_user_role', computing_id=computing_id)

        ExecMember.objects.create(cio=cio, user_profile=user_profile, role=role_title)
        if user_profile.role != 'club_exec':
            user_profile.role = 'club_exec'
            user_profile.save()

        messages.success(
            request,
            f'Added {user_profile.first_name or user_profile.computing_id} as {role_title} of {cio.name}.',
        )
        return redirect('admin_panel:change_user_role', computing_id=computing_id)


class RemoveExecMembershipView(View):
    @user_admin_required
    def post(self, request, computing_id, exec_pk):
        user_profile = get_object_or_404(UserProfile, computing_id=computing_id)
        if user_profile.role == 'user_admin':
            return redirect('admin_panel:dashboard')

        ExecMember.objects.filter(pk=exec_pk, user_profile=user_profile).delete()

        if not ExecMember.objects.filter(user_profile=user_profile).exists():
            user_profile.role = 'standard_user'
            user_profile.save()

        return redirect('admin_panel:change_user_role', computing_id=computing_id)
