from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "MITRUN · Administration Django"
admin.site.site_title = "MITRUN"
admin.site.index_title = "Administration"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.profiles.urls")),
    path("", include("apps.professional_profiles.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.payments.urls")),
    path("", include("apps.finance.urls")),
    path("", include("apps.facilities.urls")),
    path("", include("apps.bookings.urls")),
    path("", include("apps.reviews.urls")),
    path("", include("apps.offers.urls")),
    path("", include("apps.marketplace.urls")),
    path("", include("apps.posts.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.communities.urls")),
    path("", include("apps.messaging.urls")),
    path("", include("apps.events.urls")),
    path("", include("apps.pro_space.urls")),
    # En dernier : les pages dédiées (demandes pro, certifications) passent avant les sections génériques.
    path("", include("apps.backoffice.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
