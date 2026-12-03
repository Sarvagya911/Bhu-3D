from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class StaffAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.admin = users.objects.create_superuser('admin', password='StrongAdminPass!123')
        cls.officer = users.objects.create_user('officer', password='StrongOfficerPass!123', is_staff=True)

    def test_only_superuser_can_manage_staff(self):
        page = reverse('staff_accounts')
        self.assertRedirects(self.client.get(page), f'/officer-login/?next={page}')
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(page).status_code, 403)
        self.assertEqual(self.client.post(reverse('delete_staff_account', args=[self.officer.pk]),
                                          {'confirm_username': 'officer'}).status_code, 403)
        self.assertTrue(get_user_model().objects.filter(pk=self.officer.pk).exists())

    def test_admin_creates_staff_with_cadastre_permissions_and_can_remove_it(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('staff_accounts')), 'Add a staff member')
        response = self.client.post(reverse('staff_accounts'), {
            'username': 'surveyor', 'email': 'surveyor@example.invalid',
            'password1': 'UniqueStrongPass!123', 'password2': 'UniqueStrongPass!123',
        })
        self.assertRedirects(response, reverse('staff_accounts'))
        staff = get_user_model().objects.get(username='surveyor')
        self.assertTrue(staff.is_staff)
        self.assertFalse(staff.is_superuser)
        self.assertTrue(staff.check_password('UniqueStrongPass!123'))
        self.assertTrue(staff.has_perm('cadastre.change_registrationapplication'))
        self.assertTrue(staff.has_perm('cadastre.change_landparcel'))
        self.assertFalse(staff.has_perm('auth.add_user'))
        self.assertEqual(self.client.get(reverse('delete_staff_account', args=[staff.pk])).status_code, 405)
        self.client.post(reverse('delete_staff_account', args=[staff.pk]), {'confirm_username': 'wrong'})
        self.assertTrue(get_user_model().objects.filter(pk=staff.pk).exists())
        self.client.post(reverse('delete_staff_account', args=[staff.pk]), {'confirm_username': 'surveyor'})
        self.assertFalse(get_user_model().objects.filter(pk=staff.pk).exists())

    def test_invalid_password_and_superuser_are_protected(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('staff_accounts'), {
            'username': 'weak', 'password1': '123', 'password2': '123',
        })
        self.assertFalse(get_user_model().objects.filter(username='weak').exists())
        self.assertEqual(self.client.post(reverse('delete_staff_account', args=[self.admin.pk]),
                                          {'confirm_username': 'admin'}).status_code, 404)
