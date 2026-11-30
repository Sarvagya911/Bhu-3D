from django.test import TestCase
from django.urls import reverse


class LegalPagesTests(TestCase):
    def test_policies_are_public_and_linked(self):
        for name in ('privacy_policy', 'terms_policy', 'cookie_policy', 'refund_policy'):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Legal information')
            for linked in ('privacy_policy', 'terms_policy', 'cookie_policy', 'refund_policy'):
                self.assertContains(response, reverse(linked))

    def test_refund_page_does_not_promise_paid_services(self):
        self.assertContains(self.client.get(reverse('refund_policy')), 'no paid product')
