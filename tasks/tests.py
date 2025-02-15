from django.test import TestCase


class SampleTestCase(TestCase):
    def test_placeholder(self):
        """Test plug to verify the performance of the test environment."""
        self.assertEqual(1, 1)
