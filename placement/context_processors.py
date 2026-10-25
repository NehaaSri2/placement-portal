from .models import Notification


def notification_count(request):
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).count()
        return {'unread_notif_count': unread_count}
    return {'unread_notif_count': 0}