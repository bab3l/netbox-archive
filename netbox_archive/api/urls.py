from netbox.api.routers import NetBoxRouter

from .views import ArchivedDeletionViewSet

app_name = "netbox_archive-api"

router = NetBoxRouter()
router.register("archived-deletions", ArchivedDeletionViewSet)

urlpatterns = router.urls
