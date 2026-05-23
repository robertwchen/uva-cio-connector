from django.contrib import messages
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
import json

from accounts.models import UserProfile
from .models import Conversation, Message


def _login_redirect(request):
    return redirect(f"/accounts/google/login/?next={request.path}")


def _get_current_user_profile(request):
    if not request.user.is_authenticated:
        return None
    return UserProfile.objects.filter(user=request.user).first()


def _conversation_for_pair(profile_a, profile_b):
    return Conversation.objects.filter(
        (Q(user1=profile_a) & Q(user2=profile_b))
        | (Q(user1=profile_b) & Q(user2=profile_a))
    ).first()


def _conversation_rows_for_profile(user_profile):
    conversations = Conversation.objects.filter(
        Q(user1=user_profile) | Q(user2=user_profile)
    ).order_by("-updated_at")

    rows = []
    for conversation in conversations:
        other_user = conversation.user2 if conversation.user1_id == user_profile.id else conversation.user1
        last_message = conversation.messages.order_by("-timestamp").first()
        unread_count = conversation.messages.filter(receiver=user_profile, is_read=False).count()
        rows.append(
            {
                "id": conversation.id,
                "other_user": other_user,
                "last_message": last_message,
                "updated_at": conversation.updated_at,
                "unread_count": unread_count,
            }
        )
    return rows


class IndexView(View):
    template_name = "messaging/index.html"

    def get(self, request):
        if not request.user.is_authenticated:
            return _login_redirect(request)

        user_profile = _get_current_user_profile(request)
        if not user_profile:
            return _login_redirect(request)

        query = request.GET.get("q", "").strip()
        #search bar (filters users)
        new_query = request.GET.get("new_q", "").strip()
        all_conversations = _conversation_rows_for_profile(user_profile)
        # Filter conversations by navbar search
        if query:
            conversations = [
                conv for conv in all_conversations
                if query.lower() in (conv["other_user"].first_name or '').lower()
                or query.lower() in (conv["other_user"].last_name or '').lower()
                or query.lower() in (conv["other_user"].computing_id or '').lower()
            ]
        else:
            conversations = all_conversations

        # Filter users for new conversation search
        search_results = []
        if new_query:
            search_results = UserProfile.objects.filter(
                Q(first_name__icontains=new_query)
                | Q(last_name__icontains=new_query)
                | Q(computing_id__icontains=new_query)
            ).exclude(id=user_profile.id).exclude(role='user_admin')[:15]

        # Pass both search queries to template for independent search bars
        context = {
            "conversations": conversations,
            "search_query": query,  # for navbar
            "new_search_query": new_query,  # for new conversation
            "search_results": search_results,
            "search_context": "messages",
        }
        return render(request, self.template_name, context)


class StartConversationView(View):
    def post(self, request, user_profile_id):
        if not request.user.is_authenticated:
            return _login_redirect(request)

        current_profile = _get_current_user_profile(request)
        if not current_profile:
            return _login_redirect(request)

        target_profile = get_object_or_404(UserProfile, id=user_profile_id)
        if target_profile.id == current_profile.id:
            messages.error(request, "You cannot start a conversation with yourself.")
            return redirect("messaging:index")
        
        # prevent messaging user_admin accounts
        if target_profile.role == 'user_admin':
            messages.error(request, "You cannot message user administrators.")
            return redirect("messaging:index")

        conversation = _conversation_for_pair(current_profile, target_profile)
        if not conversation:
            conversation = Conversation.objects.create(user1=current_profile, user2=target_profile)

        return redirect("messaging:detail", conversation_id=conversation.id)


class DetailView(View):
    template_name = "messaging/detail.html"

    def get(self, request, conversation_id):
        if not request.user.is_authenticated:
            return _login_redirect(request)

        user_profile = _get_current_user_profile(request)
        if not user_profile:
            return _login_redirect(request)

        conversation = get_object_or_404(Conversation, id=conversation_id)
        if user_profile.id not in {conversation.user1_id, conversation.user2_id}:
            raise Http404("Conversation not found")

        other_user = conversation.user2 if conversation.user1_id == user_profile.id else conversation.user1
        messages_in_thread = conversation.messages.select_related("sender", "receiver").order_by("timestamp")
        conversation.messages.filter(receiver=user_profile, is_read=False).update(is_read=True)

        context = {
            "conversation": conversation,
            "other_user": other_user,
            "messages": messages_in_thread,
            "current_user_id": user_profile.id,
        }
        return render(request, self.template_name, context)


@method_decorator(require_http_methods(["GET"]), name="dispatch")
class GetNewMessagesView(View):
    """AJAX endpoint to get new messages for a conversation"""
    
    def get(self, request, conversation_id):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Not authenticated"}, status=401)
        
        user_profile = _get_current_user_profile(request)
        if not user_profile:
            return JsonResponse({"error": "User profile not found"}, status=401)
        
        conversation = get_object_or_404(Conversation, id=conversation_id)
        if user_profile.id not in {conversation.user1_id, conversation.user2_id}:
            return JsonResponse({"error": "Conversation not found"}, status=404)
        
        # Get last_message_id from query params to only fetch newer messages
        last_message_id = request.GET.get("last_message_id", 0)
        
        messages_query = conversation.messages.filter(id__gt=last_message_id).select_related("sender")
        
        messages_data = []
        for msg in messages_query:
            messages_data.append({
                "id": msg.id,
                "sender_computing_id": msg.sender.computing_id,
                "sender_first_name": msg.sender.first_name,
                "sender_last_name": msg.sender.last_name,
                "content": msg.content,
                "timestamp": msg.timestamp.strftime("%b %d, %I:%M %p"),
                "is_sent_by_user": msg.sender_id == user_profile.id,
            })
        
        return JsonResponse({"messages": messages_data})


@method_decorator(require_http_methods(["POST"]), name="dispatch")
class SendMessageView(View):
    """AJAX endpoint to send a message"""
    
    def post(self, request, conversation_id):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Not authenticated"}, status=401)
        
        user_profile = _get_current_user_profile(request)
        if not user_profile:
            return JsonResponse({"error": "User profile not found"}, status=401)
        
        conversation = get_object_or_404(Conversation, id=conversation_id)
        if user_profile.id not in {conversation.user1_id, conversation.user2_id}:
            return JsonResponse({"error": "Conversation not found"}, status=404)
        
        try:
            data = json.loads(request.body)
            content = data.get("content", "").strip()
        except json.JSONDecodeError:
            content = request.POST.get("content", "").strip()
        
        if not content:
            return JsonResponse({"error": "Message cannot be empty"}, status=400)
        
        # Determine receiver
        receiver = conversation.user2 if conversation.user1_id == user_profile.id else conversation.user1
        
        # Create message
        message = Message.objects.create(
            conversation=conversation,
            sender=user_profile,
            receiver=receiver,
            content=content,
            is_read=False
        )
        
        # Update conversation timestamp
        conversation.save()
        
        return JsonResponse({
            "id": message.id,
            "sender_computing_id": message.sender.computing_id,
            "sender_first_name": message.sender.first_name,
            "sender_last_name": message.sender.last_name,
            "content": message.content,
            "timestamp": message.timestamp.strftime("%b %d, %I:%M %p"),
            "is_sent_by_user": True,
        })