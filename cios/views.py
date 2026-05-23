from django.shortcuts import render, redirect, get_object_or_404
from django.views import View, generic
from django.db.models import Q, Count
from django.utils import timezone
import os
from django.contrib import messages
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from .models import CIO, ExecMember, Favorite, Event, EventRSVP, JoinRequest, Membership
from .forms import CIOForm, EventForm
from accounts.models import UserProfile


# helper function to update a user's role in the user_profile table whenever the cio exec members are updated
# standard_user --> club_exec
def promote_user_to_club_exec(user_profile):
    if user_profile and user_profile.role == 'standard_user':
        user_profile.role = 'club_exec'
        user_profile.save()


# same thing, but for other direction
# club_exec --> standard_user
def demote_user_if_no_exec_roles(user_profile):
    if not user_profile or user_profile.role == 'user_admin':
        return

    has_exec_role = ExecMember.objects.filter(user_profile=user_profile).exists()

    # only downgrade them if they don't exist at all within the execmember table
    if not has_exec_role and user_profile.role == 'club_exec':
        user_profile.role = 'standard_user'
        user_profile.save()


class CreateCIOView(View):
    def get(self, request):
        form = CIOForm()
        return render(request, 'cios/create_cio.html', {'form': form})

    def post(self, request):
        form = CIOForm(request.POST, request.FILES)
        if form.is_valid():
            cio = form.save()
            return redirect('cios:detail', pk=cio.pk)
        return render(request, 'cios/create_cio.html', {'form': form})


class EditCIOView(View):
    def get(self, request, pk):
        cio = get_object_or_404(CIO, pk=pk)
        form = CIOForm(instance=cio)
        return render(request, 'cios/cio_edit.html', {'form': form, 'cio': cio})

    def post(self, request, pk):
        cio = get_object_or_404(CIO, pk=pk)
        form = CIOForm(request.POST, request.FILES, instance=cio)
        if form.is_valid():
            form.save()
            return redirect('cios:detail', pk=cio.pk)
        return render(request, 'cios/cio_edit.html', {'form': form, 'cio': cio})


def get_user_profile(request):
    if not request.user.is_authenticated:
        return None
    return UserProfile.objects.filter(user=request.user).first()


def get_favorite_cio_ids(user_profile):
    if not user_profile:
        return set()
    return set(
        Favorite.objects.filter(user_profile=user_profile).values_list('cio_id', flat=True)
    )


def has_cio_edit_permission(cio, user_profile):
    if not user_profile:
        return False
    return ExecMember.objects.filter(cio=cio, user_profile=user_profile, can_edit=True).exists()


def get_event_rsvp_context(events_queryset, user_profile):
    event_ids = list(events_queryset.values_list('id', flat=True))
    if not event_ids:
        return set(), {}

    rsvp_counts = {
        item['event_id']: item['count']
        for item in (
            EventRSVP.objects.filter(event_id__in=event_ids)
            .values('event_id')
            .annotate(count=Count('id'))
        )
    }

    rsvped_event_ids = set()
    if user_profile:
        rsvped_event_ids = set(
            EventRSVP.objects.filter(event_id__in=event_ids, user_profile=user_profile)
            .values_list('event_id', flat=True)
        )

    return rsvped_event_ids, rsvp_counts


def annotate_events_with_rsvp(events_queryset, user_profile):
    rsvped_event_ids, rsvp_counts = get_event_rsvp_context(events_queryset, user_profile)
    events = list(events_queryset)
    for event in events:
        event.rsvp_count = rsvp_counts.get(event.id, 0)
        event.is_rsvped = event.id in rsvped_event_ids
    return events


def get_upcoming_events_queryset(queryset):
    """Return only events that are still upcoming in local time."""
    now_local = timezone.localtime()
    today = now_local.date()
    now_time = now_local.time().replace(microsecond=0)

    return queryset.filter(
        Q(event_date__gt=today)
        | Q(event_date=today, event_time__isnull=True)
        | Q(event_date=today, event_time__gt=now_time)
    )


def parse_positive_int(raw_value):
    value = (raw_value or '').strip()
    if not value:
        return None
    if not value.isdigit():
        return 'invalid'
    parsed = int(value)
    if parsed <= 0:
        return 'invalid'
    return parsed


ALLOWED_BACKGROUND_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_BACKGROUND_MIME_TYPES = {'image/jpeg', 'image/png', 'image/webp'}


def validate_background_image(uploaded_file):
    if not uploaded_file:
        return None

    _, ext = os.path.splitext(uploaded_file.name or '')
    ext = ext.lower()
    if ext not in ALLOWED_BACKGROUND_EXTENSIONS:
        return 'Background image must be a JPG, JPEG, PNG, or WEBP file.'

    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower()
    if content_type and content_type not in ALLOWED_BACKGROUND_MIME_TYPES:
        return 'Background image must be a JPG, JPEG, PNG, or WEBP file.'

    return None


def normalize_and_validate_social_links(raw_value):
    raw = (raw_value or '').strip()
    if not raw:
        return '', None

    validator = URLValidator(schemes=['http', 'https'])
    links = []
    for part in raw.replace(',', '\n').splitlines():
        link = part.strip()
        if not link:
            continue
        try:
            validator(link)
        except ValidationError:
            return '', f'Invalid social/external URL: "{link}". Please include http:// or https://'
        links.append(link)

    # remove duplicates while preserving order
    deduped = list(dict.fromkeys(links))
    return '\n'.join(deduped), None


def social_links_for_display(raw_value):
    normalized, _ = normalize_and_validate_social_links(raw_value)
    return normalized.splitlines() if normalized else []


def normalize_and_validate_website(raw_value):
    raw = (raw_value or '').strip()
    if not raw:
        return '', None

    validator = URLValidator(schemes=['http', 'https'])
    try:
        validator(raw)
    except ValidationError:
        return '', f'Invalid website URL: "{raw}". Please include http:// or https://'
    return raw, None


class UpcomingEventsView(generic.TemplateView):
    template_name = "cios/upcoming_events.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        events_qs = get_upcoming_events_queryset(
            Event.objects.select_related('cio')
        ).order_by('event_date', 'event_time', 'title')
        user_profile = get_user_profile(self.request)
        events = annotate_events_with_rsvp(events_qs, user_profile)

        context['events'] = events
        context["search_context"] = "none"
        return context


class IndexView(generic.ListView):
    model = CIO
    template_name = "cios/index.html"
    context_object_name = "cios"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_profile = get_user_profile(self.request)
        context["favorite_cio_ids"] = get_favorite_cio_ids(user_profile)
        context["search_context"] = "none"
        return context


class DetailView(generic.DetailView):
    def get(self, request, pk):
        cio = get_object_or_404(CIO, pk=pk)

        user_profile = get_user_profile(request)
        is_exec = has_cio_edit_permission(cio, user_profile)
        exec_members = cio.exec_members.select_related('user_profile').all()
        is_favorited = Favorite.objects.filter(user_profile=user_profile, cio=cio).exists() if user_profile else False
        upcoming_events_qs = get_upcoming_events_queryset(cio.events.all()).order_by('event_date', 'event_time', 'title')
        upcoming_events = annotate_events_with_rsvp(upcoming_events_qs, user_profile)

        is_member = Membership.objects.filter(cio=cio, user_profile=user_profile).exists() if user_profile else False
        member_count = Membership.objects.filter(cio=cio).count()
        pending_request = JoinRequest.objects.filter(cio=cio, user_profile=user_profile, status='pending').first() if user_profile else None
        denied_request = JoinRequest.objects.filter(cio=cio, user_profile=user_profile, status='denied').order_by('-created_at').first() if user_profile else None
        pending_request_count = JoinRequest.objects.filter(cio=cio, status='pending').count() if is_exec else 0

        return render(request, 'cios/cio_detail.html', {
            'cio': cio,
            'is_exec': is_exec,
            'exec_members': exec_members,
            'is_favorited': is_favorited,
            'upcoming_events': upcoming_events,
            'event_form': EventForm(),
            'is_member': is_member,
            'member_count': member_count,
            'pending_request': pending_request,
            'denied_request': denied_request,
            'pending_request_count': pending_request_count,
            'social_links_list': social_links_for_display(cio.social_links),
            'search_context': 'none',
        })


class ToggleEventRSVPView(View):
    def post(self, request, event_pk):
        if not request.user.is_authenticated:
            next_url = request.POST.get('next', '/cios/upcoming-events/')
            return redirect(f'/accounts/google/login/?next={next_url}')

        event = get_object_or_404(Event, pk=event_pk)
        user_profile = get_user_profile(request)
        if not user_profile:
            return redirect('cios:upcoming_events')

        existing = EventRSVP.objects.filter(event=event, user_profile=user_profile).first()
        if existing:
            existing.delete()
            messages.success(request, f'Your RSVP for "{event.title}" has been cancelled.')
        else:
            EventRSVP.objects.create(event=event, user_profile=user_profile)
            messages.success(request, f'You have RSVP\'d to "{event.title}".')

        next_url = request.POST.get('next')
        if next_url:
            return redirect(next_url)
        return redirect('cios:upcoming_events')


class AddEventView(View):
    def _login_redirect(self, pk):
        return redirect(f'/accounts/google/login/?next=/cios/{pk}/')

    def post(self, request, pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk)

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)
        is_exec = has_cio_edit_permission(cio, user_profile)
        if not is_exec:
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('You do not have permission to add events for this CIO.')

        # Save the new event directly under the current CIO.
        form = EventForm(request.POST)
        if form.is_valid():
            event = form.save(commit=False)
            event.cio = cio
            event.created_by = user_profile
            event.save()
            return redirect('cios:detail', pk=pk)

        exec_members = cio.exec_members.select_related('user_profile').all()
        is_favorited = Favorite.objects.filter(user_profile=user_profile, cio=cio).exists() if user_profile else False
        upcoming_events_qs = get_upcoming_events_queryset(cio.events.all()).order_by('event_date', 'event_time', 'title')
        upcoming_events = annotate_events_with_rsvp(upcoming_events_qs, user_profile)
        return render(request, 'cios/cio_detail.html', {
            'cio': cio,
            'is_exec': is_exec,
            'exec_members': exec_members,
            'is_favorited': is_favorited,
            'upcoming_events': upcoming_events,
            'event_form': form,
            'search_context': 'none',
        })


class EditEventView(View):
    def _login_redirect(self, cio_pk, event_pk):
        return redirect(f'/accounts/google/login/?next=/cios/{cio_pk}/events/{event_pk}/edit/')

    def _get_event_or_404(self, cio, event_pk):
        return get_object_or_404(Event, pk=event_pk, cio=cio)

    def _check_exec(self, request, cio):
        user_profile = get_user_profile(request)
        return has_cio_edit_permission(cio, user_profile)

    def get(self, request, pk, event_pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk, event_pk)

        cio = get_object_or_404(CIO, pk=pk)
        if not self._check_exec(request, cio):
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('You do not have permission to edit events for this CIO.')

        event = self._get_event_or_404(cio, event_pk)
        form = EventForm(instance=event)
        return render(request, 'cios/event_edit.html', {
            'cio': cio,
            'event': event,
            'event_form': form,
            'search_context': 'none',
        })

    def post(self, request, pk, event_pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk, event_pk)

        cio = get_object_or_404(CIO, pk=pk)
        if not self._check_exec(request, cio):
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('You do not have permission to edit events for this CIO.')

        event = self._get_event_or_404(cio, event_pk)
        form = EventForm(request.POST, instance=event)
        if form.is_valid():
            edited_event = form.save(commit=False)
            edited_event.cio = cio
            edited_event.created_by = event.created_by
            edited_event.save()
            return redirect('cios:detail', pk=pk)

        return render(request, 'cios/event_edit.html', {
            'cio': cio,
            'event': event,
            'event_form': form,
            'search_context': 'none',
        })


class CiosView(generic.ListView):
    model = CIO
    template_name = "cios/cios.html"
    context_object_name = "cios"

    def get_queryset(self):
        qs = super().get_queryset()

        # search
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(name__icontains=q)

        # filter by time commitment (native integer field)
        time_commitment = self.request.GET.get('time_commitment', '').strip()
        if time_commitment == 'lt2':
            qs = qs.filter(time_commitment__lt=2)
        elif time_commitment == '2-5':
            qs = qs.filter(time_commitment__gte=2, time_commitment__lte=5)
        elif time_commitment == '5-10':
            qs = qs.filter(time_commitment__gte=5, time_commitment__lte=10)
        elif time_commitment == '10plus':
            qs = qs.filter(time_commitment__gt=10)

        cios = list(qs)

        # sorting
        sort = self.request.GET.get('sort', 'name')

        if sort == 'time_commitment':
            cios.sort(key=lambda cio: (cio.time_commitment is None, cio.time_commitment or 0, cio.name.lower()))

        elif sort == 'popularity':
            counts = {
                row['cio_id']: row['total']
                for row in Membership.objects.values('cio_id').annotate(total=Count('id'))
            }
            cios.sort(key=lambda cio: (-counts.get(cio.id, 0), cio.name.lower()))

        elif sort == 'recency':
            cios.sort(key=lambda cio: (cio.created_at is None, -(cio.created_at.timestamp() if cio.created_at else 0), cio.name.lower()))

        else:
            cios.sort(key=lambda cio: cio.name.lower())

        return cios

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_profile = get_user_profile(self.request)
        context["favorite_cio_ids"] = get_favorite_cio_ids(user_profile)
        context["search_context"] = "cios"
        context["search_query"] = self.request.GET.get("q", "").strip()
        return context


class EditView(View):
    def _login_redirect(self, pk):
        return redirect(f'/accounts/google/login/?next=/cios/{pk}/edit/')

    def _get_cio_or_404(self, pk):
        try:
            return CIO.objects.get(pk=pk)
        except CIO.DoesNotExist:
            from django.http import Http404
            raise Http404

    def _check_exec(self, request, cio):
        if not request.user.is_authenticated:
            return False
        user_profile = UserProfile.objects.filter(user=request.user).first()
        return has_cio_edit_permission(cio, user_profile)

    def get(self, request, pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk)
        cio = self._get_cio_or_404(pk)
        if not self._check_exec(request, cio):
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('You do not have permission to edit this CIO.')
        exec_members = cio.exec_members.select_related('user_profile').all()
        return render(request, 'cios/cio_edit.html', {
            'cio': cio,
            'exec_members': exec_members,
            'search_context': 'none',
        })

    def post(self, request, pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk)
        cio = self._get_cio_or_404(pk)
        if not self._check_exec(request, cio):
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('You do not have permission to edit this CIO.')

        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        time_commitment_raw = request.POST.get('time_commitment', '').strip()
        social_links_raw = request.POST.get('social_links', '').strip()
        social_links_raw = request.POST.get('social_links', '').strip()

        errors = []
        field_errors = {}
        if not name:
            errors.append('Organization name is required.')
        if not description:
            errors.append('Organization description is required.')

        parsed_time = parse_positive_int(time_commitment_raw)
        if parsed_time == 'invalid':
            field_errors['time_commitment'] = 'Weekly time commitment must be a positive whole number.'
        time_commitment = parsed_time if parsed_time not in (None, 'invalid') else None

        background = request.FILES.get('background')
        background_error = validate_background_image(background)
        if background_error:
            field_errors['background'] = background_error

        normalized_social_links, social_links_error = normalize_and_validate_social_links(social_links_raw)
        if social_links_error:
            field_errors['social_links'] = social_links_error

        website_raw = request.POST.get('cio_url', '').strip()
        normalized_website, website_error = normalize_and_validate_website(website_raw)
        if website_error:
            field_errors['cio_url'] = website_error

        if errors or field_errors:
            exec_members = cio.exec_members.select_related('user_profile').all()
            return render(request, 'cios/cio_edit.html', {
                'cio': cio,
                'exec_members': exec_members,
                'errors': errors,
                'field_errors': field_errors,
                'data': request.POST,
                'search_context': 'none',
            })

        roles = request.POST.getlist('exec_role[]')
        computing_ids = request.POST.getlist('exec_computing_id[]')
        can_edit_values = request.POST.getlist('exec_can_edit[]')

        filled_ids = [cid for cid in computing_ids if cid.strip()]
        if not filled_ids:
            errors.append('At least one executive member is required.')

        has_editor = False
        for idx, computing_id in enumerate(computing_ids):
            cid = computing_id.strip()
            if cid:
                can_edit = (can_edit_values[idx] if idx < len(can_edit_values) else '0') == '1'
                if can_edit:
                    has_editor = True
                    break
        if not has_editor:
            errors.append('At least one executive member must have CIO editing permission.')

        for computing_id in computing_ids:
            if computing_id.strip():
                cid = computing_id.strip().lower()
                profile = UserProfile.objects.filter(computing_id=cid).first()
                if not profile:
                    errors.append(f"Computing ID '{cid}' does not exist.")
                elif profile.role == 'user_admin':
                    errors.append(f"Computing ID '{cid}' is a user admin and cannot be added as an exec member.")

        if errors or field_errors:
            exec_members = cio.exec_members.select_related('user_profile').all()
            return render(request, 'cios/cio_edit.html', {
                'cio': cio,
                'exec_members': exec_members,
                'errors': errors,
                'field_errors': field_errors,
                'data': request.POST,
                'search_context': 'none',
            })

        cio.name = name
        cio.description = description
        cio.category = request.POST.get('category', 'other')
        if background:
            cio.background = background
        cio.website = normalized_website
        cio.social_links = normalized_social_links
        cio.email = request.POST.get('cio_email', '')
        cio.time_commitment = time_commitment
        cio.dues = request.POST.get('dues', '')
        cio.application_process = request.POST.get('application_process', '')
        cio.meeting_time = request.POST.get('meeting_time', '')
        cio.meeting_location = request.POST.get('meeting_location', '')
        cio.save()

        old_exec_members = list(cio.exec_members.all())
        old_exec_profiles = [member.user_profile for member in old_exec_members]

        cio.exec_members.all().delete()

        for profile in old_exec_profiles:
            demote_user_if_no_exec_roles(profile)

        for idx, (role, computing_id) in enumerate(zip(roles, computing_ids)):
            cid = computing_id.strip().lower()
            if cid:
                profile = UserProfile.objects.filter(computing_id=cid).first()
                can_edit = (can_edit_values[idx] if idx < len(can_edit_values) else '0') == '1'
                ExecMember.objects.create(cio=cio, role=role, can_edit=can_edit, user_profile=profile)
                promote_user_to_club_exec(profile)

        return redirect('cios:detail', pk=pk)


class CreateView(View):
    def _login_redirect(self):
        return redirect('/accounts/google/login/?next=/cios/create/')

    def get(self, request):
        if not request.user.is_authenticated:
            return self._login_redirect()
        return render(request, "cios/create_cio.html", {'search_context': 'none'})

    def post(self, request):
        if not request.user.is_authenticated:
            return self._login_redirect()

        creator_profile = UserProfile.objects.filter(user=request.user).first()

        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        category = request.POST.get('category', 'other')
        time_commitment_raw = request.POST.get('time_commitment', '').strip()
        social_links_raw = request.POST.get('social_links', '').strip()

        errors = []
        field_errors = {}
        if not name:
            errors.append('Organization name is required.')
        if not description:
            errors.append('Organization description is required.')

        parsed_time = parse_positive_int(time_commitment_raw)
        if parsed_time == 'invalid':
            field_errors['time_commitment'] = 'Weekly time commitment must be a positive whole number.'
        time_commitment = parsed_time if parsed_time not in (None, 'invalid') else None

        background = request.FILES.get('background')
        background_error = validate_background_image(background)
        if background_error:
            field_errors['background'] = background_error

        normalized_social_links, social_links_error = normalize_and_validate_social_links(social_links_raw)
        if social_links_error:
            field_errors['social_links'] = social_links_error

        website_raw = request.POST.get('cio_url', '').strip()
        normalized_website, website_error = normalize_and_validate_website(website_raw)
        if website_error:
            field_errors['cio_url'] = website_error

        roles = request.POST.getlist('exec_role[]')
        computing_ids = request.POST.getlist('exec_computing_id[]')
        can_edit_values = request.POST.getlist('exec_can_edit[]')

        filled_ids = [cid for cid in computing_ids if cid.strip()]
        if not filled_ids:
            errors.append('At least one executive member is required.')

        normalized_filled_ids = [cid.strip().lower() for cid in computing_ids if cid.strip()]
        has_editor = False
        for idx, computing_id in enumerate(computing_ids):
            cid = computing_id.strip()
            if cid:
                can_edit = (can_edit_values[idx] if idx < len(can_edit_values) else '0') == '1'
                if can_edit:
                    has_editor = True
                    break

        creator_will_be_auto_added = bool(
            creator_profile and creator_profile.computing_id not in normalized_filled_ids
        )
        if not has_editor and not creator_will_be_auto_added:
            errors.append('At least one executive member must have CIO editing permission.')

        for computing_id in computing_ids:
            if computing_id.strip():
                cid = computing_id.strip().lower()
                profile = UserProfile.objects.filter(computing_id=cid).first()
                if not profile:
                    errors.append(f"Computing ID '{cid}' does not exist.")
                elif profile.role == 'user_admin':
                    errors.append(f"Computing ID '{cid}' is a user admin and cannot be added as an exec member.")

        if errors or field_errors:
            return render(request, "cios/create_cio.html", {
                'errors': errors,
                'field_errors': field_errors,
                'data': request.POST,
                'search_context': 'none',
            })

        cio = CIO.objects.create(
            name=name,
            background=background,
            description=description,
            category=category,
            website=normalized_website,
            social_links=normalized_social_links,
            email=request.POST.get('cio_email', ''),
            time_commitment=time_commitment,
            dues=request.POST.get('dues', ''),
            application_process=request.POST.get('application_process', ''),
            meeting_time=request.POST.get('meeting_time', ''),
            meeting_location=request.POST.get('meeting_location', ''),
            created_by=creator_profile,
        )
        roles = request.POST.getlist('exec_role[]')
        computing_ids = request.POST.getlist('exec_computing_id[]')

        added_ids = set()
        for idx, (role, computing_id) in enumerate(zip(roles, computing_ids)):
            cid = computing_id.strip().lower()
            if cid:
                profile = UserProfile.objects.filter(computing_id=cid).first()
                can_edit = (can_edit_values[idx] if idx < len(can_edit_values) else '0') == '1'
                ExecMember.objects.create(cio=cio, role=role, can_edit=can_edit, user_profile=profile)
                promote_user_to_club_exec(profile)
                added_ids.add(cid)

        if creator_profile and creator_profile.computing_id not in added_ids:
            ExecMember.objects.create(cio=cio, role='President', can_edit=True, user_profile=creator_profile)
            promote_user_to_club_exec(creator_profile)

        return redirect('cios:detail', pk=cio.pk)


class ToggleFavoriteView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return redirect(f'/accounts/google/login/?next=/cios/{pk}/')

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)

        if not user_profile:
            return redirect('cios:detail', pk=pk)

        favorite, created = Favorite.objects.get_or_create(
            user_profile=user_profile,
            cio=cio,
        )

        if not created:
            favorite.delete()

        next_url = request.POST.get('next')
        if next_url:
            return redirect(next_url)

        return redirect('cios:detail', pk=pk)


class BookmarksView(generic.ListView):
    template_name = "cios/bookmarks.html"
    context_object_name = "cios"

    def get_queryset(self):
        user_profile = get_user_profile(self.request)
        if not user_profile:
            return CIO.objects.none()

        qs = CIO.objects.filter(
            favorited_by__user_profile=user_profile
        ).distinct()

        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(name__icontains=q)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_profile = get_user_profile(self.request)
        context["favorite_cio_ids"] = get_favorite_cio_ids(user_profile)
        context["search_context"] = "bookmarks"
        context["search_query"] = self.request.GET.get("q", "").strip()
        return context


class JoinCIOView(View):
    def _login_redirect(self, pk):
        return redirect(f'/accounts/google/login/?next=/cios/{pk}/join/')

    def _can_apply(self, cio, user_profile):
        if not user_profile:
            return False
        if ExecMember.objects.filter(cio=cio, user_profile=user_profile).exists():
            return False
        if Membership.objects.filter(cio=cio, user_profile=user_profile).exists():
            return False
        if JoinRequest.objects.filter(cio=cio, user_profile=user_profile, status='pending').exists():
            return False
        return True

    def get(self, request, pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk)

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)

        if not self._can_apply(cio, user_profile):
            return redirect('cios:detail', pk=pk)

        return render(request, 'cios/join_cio.html', {'cio': cio})

    def post(self, request, pk):
        if not request.user.is_authenticated:
            return self._login_redirect(pk)

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)

        if not self._can_apply(cio, user_profile):
            return redirect('cios:detail', pk=pk)

        resume = request.FILES.get('resume')
        if resume and not resume.name.lower().endswith('.pdf'):
            return render(request, 'cios/join_cio.html', {
                'cio': cio,
                'error': 'Only PDF files are accepted for resumes.',
                'why_join': request.POST.get('why_join', ''),
            })

        JoinRequest.objects.filter(cio=cio, user_profile=user_profile, status='denied').delete()
        JoinRequest.objects.create(
            cio=cio,
            user_profile=user_profile,
            status='pending',
            why_join=request.POST.get('why_join', '').strip(),
            resume=resume,
        )

        return redirect('cios:detail', pk=pk)


class CancelJoinView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return redirect(f'/accounts/google/login/?next=/cios/{pk}/')

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)
        if user_profile:
            JoinRequest.objects.filter(cio=cio, user_profile=user_profile, status='pending').delete()

        return redirect('cios:detail', pk=pk)


class LeaveCIOView(View):
    def post(self, request, pk):
        if not request.user.is_authenticated:
            return redirect(f'/accounts/google/login/?next=/cios/{pk}/')

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)
        if user_profile:
            Membership.objects.filter(cio=cio, user_profile=user_profile).delete()

        return redirect('cios:detail', pk=pk)


class ManageRequestsView(View):
    def get(self, request, pk):
        if not request.user.is_authenticated:
            return redirect(f'/accounts/google/login/?next=/cios/{pk}/requests/')

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)
        is_exec = ExecMember.objects.filter(cio=cio, user_profile=user_profile).exists() if user_profile else False

        if not is_exec:
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('Only exec members can manage join requests.')

        pending_requests = JoinRequest.objects.filter(cio=cio, status='pending').select_related('user_profile').order_by('created_at')

        return render(request, 'cios/manage_requests.html', {
            'cio': cio,
            'pending_requests': pending_requests,
        })


class ApproveRequestView(View):
    def post(self, request, pk, request_pk):
        if not request.user.is_authenticated:
            return redirect(f'/accounts/google/login/?next=/cios/{pk}/requests/')

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)
        is_exec = ExecMember.objects.filter(cio=cio, user_profile=user_profile).exists() if user_profile else False

        if not is_exec:
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('Only exec members can approve requests.')

        join_request = get_object_or_404(JoinRequest, pk=request_pk, cio=cio, status='pending')
        Membership.objects.get_or_create(cio=cio, user_profile=join_request.user_profile)
        join_request.delete()

        return redirect('cios:manage_requests', pk=pk)


class DenyRequestView(View):
    def post(self, request, pk, request_pk):
        if not request.user.is_authenticated:
            return redirect(f'/accounts/google/login/?next=/cios/{pk}/requests/')

        cio = get_object_or_404(CIO, pk=pk)
        user_profile = get_user_profile(request)
        is_exec = ExecMember.objects.filter(cio=cio, user_profile=user_profile).exists() if user_profile else False

        if not is_exec:
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden('Only exec members can deny requests.')

        join_request = get_object_or_404(JoinRequest, pk=request_pk, cio=cio, status='pending')
        join_request.status = 'denied'
        join_request.deny_reason = request.POST.get('deny_reason', '').strip()
        join_request.save()

        return redirect('cios:manage_requests', pk=pk)
