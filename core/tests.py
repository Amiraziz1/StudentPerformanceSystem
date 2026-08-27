from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .forms import MarkForm
from .models import CustomUser, Mark, Student, Subject


class AccessAndValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student_user = CustomUser.objects.create_user(
            username='student-user', password='strong-password-123', role=CustomUser.ROLE_STUDENT
        )
        cls.other_user = CustomUser.objects.create_user(
            username='other-user', password='strong-password-123', role=CustomUser.ROLE_STUDENT
        )
        cls.student = Student.objects.create(roll_no='S-001', full_name='First Student', user=cls.student_user)
        cls.other_student = Student.objects.create(roll_no='S-002', full_name='Other Student', user=cls.other_user)
        cls.subject = Subject.objects.create(name='Mathematics')

    def test_mark_form_rejects_marks_above_total(self):
        form = MarkForm(data={
            'student': self.student.pk,
            'subject': self.subject.pk,
            'exam_name': 'Final',
            'marks_obtained': 101,
            'max_marks': 100,
            'attendance_percentage': 90,
        })
        self.assertFalse(form.is_valid())
        self.assertIn('marks_obtained', form.errors)

    def test_mark_model_rejects_marks_above_total(self):
        mark = Mark(student=self.student, subject=self.subject, marks_obtained=101, max_marks=100)
        with self.assertRaises(ValidationError):
            mark.full_clean()

    def test_student_cannot_view_another_student(self):
        self.client.force_login(self.student_user)
        response = self.client.get(reverse('student_detail', args=[self.other_student.pk]))
        self.assertRedirects(response, reverse('dashboard_student'))

    def test_student_can_view_own_profile(self):
        self.client.force_login(self.student_user)
        response = self.client.get(reverse('student_detail', args=[self.student.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'First Student')

    def test_public_home_is_available(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Student Performance Analysis')
