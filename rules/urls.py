from rest_framework.routers import DefaultRouter

from apivalidator.rules.views import RuleViewSet


router = DefaultRouter(trailing_slash=False)
router.register("rules", RuleViewSet, basename="rule")

urlpatterns = router.urls
