import datetime
from django.test import TestCase
from django.utils import timezone
from tracker.models import ElectricityRate  

class YourExistingTestCase(TestCase):
    def setUp(self):
        super().setUp()
        ElectricityRate.objects.create(
            rate_per_kwh=10.00,
            effective_date=timezone.localdate() - datetime.timedelta(days=365),
        )
class TrackerSmokeTest(TestCase):
    def test_placeholder(self):
        self.assertTrue(True)